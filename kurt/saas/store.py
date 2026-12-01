"""Server-owned subscription grants, hashed device tokens and atomic quotas.

SQLite is for a single control-plane host. Account conversations are scoped to
their tenant. Provider keys and datasets are not stored here. Billing providers must update grants through
an authenticated, verified integration; clients cannot change their own plan.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import time
import uuid


class Denied(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(code)


PLANS = {"starter": {"daily": 100, "minute": 10, "concurrent": 1},
         "pro": {"daily": 1000, "minute": 30, "concurrent": 2},
         "trial": {"daily": 20, "minute": 5, "concurrent": 1}}

DEFAULT_THREAD_TITLE = "Default"
NEW_THREAD_TITLE = "New chat"


class Store:
    def __init__(self, root, *, fernet_key=None):
        """`fernet_key` encrypts at-rest secrets that reach further than an
        MFA secret or password hash (e.g. a Composio key grants direct access
        to a tenant's real connected third-party accounts): pass the
        operator's KURT_SAAS_SECRET_KEY in production. Left unset, a random
        per-process key is generated -- fine for tests, but anything encrypted
        with it becomes unreadable the moment the process restarts, so
        production must always set it explicitly."""
        from cryptography.fernet import Fernet
        self._fernet = Fernet(fernet_key.encode() if isinstance(fernet_key, str) else fernet_key or Fernet.generate_key())
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.root.chmod(0o700)
        self.path = self.root / "control.db"
        if self.path.is_symlink():
            raise ValueError("State database cannot be a symlink")
        # Create privately before SQLite opens it, without a mode-0644 interval.
        import os
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
        with self.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS tenants(id TEXT PRIMARY KEY, plan TEXT NOT NULL, active_until REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS tokens(hash TEXT PRIMARY KEY, tenant TEXT NOT NULL, expires REAL NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS counters(tenant TEXT, window TEXT, used INTEGER NOT NULL, PRIMARY KEY(tenant,window));
            CREATE TABLE IF NOT EXISTS leases(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, action TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, tenant TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS auth_counters(key TEXT, window TEXT, used INTEGER NOT NULL, PRIMARY KEY(key,window));
            CREATE TABLE IF NOT EXISTS conversations(tenant TEXT PRIMARY KEY, messages TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, title TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, label TEXT NOT NULL, created REAL NOT NULL, last_seen REAL, revoked INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS device_actions(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, device_id TEXT NOT NULL, task TEXT NOT NULL, status TEXT NOT NULL, result TEXT, created REAL NOT NULL, updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS pairing_codes(code TEXT PRIMARY KEY, tenant TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, consumed INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS oauth_pending(state TEXT PRIMARY KEY, tenant TEXT NOT NULL, code_verifier TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL);
            ''')
            try:
                db.execute("ALTER TABLE tokens ADD COLUMN device_id TEXT")
            except sqlite3.OperationalError:
                pass  # Column already added by an earlier run.
            for column in ("mfa_secret TEXT", "mfa_pending_secret TEXT",
                            "mfa_enabled INTEGER NOT NULL DEFAULT 0", "mfa_backup_codes TEXT",
                            "memory TEXT", "composio_key TEXT", "composio_tools TEXT",
                            "zapier_access_token TEXT", "zapier_refresh_token TEXT",
                            "zapier_token_expires REAL", "zapier_tools TEXT",
                            "n8n_url TEXT", "n8n_token TEXT", "n8n_tools TEXT"):
                try:
                    db.execute(f"ALTER TABLE accounts ADD COLUMN {column}")
                except sqlite3.OperationalError:
                    pass  # Column already added by an earlier run.

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def grant(self, plan, days=30, tenant=None):
        if plan not in PLANS or type(days) is not int or not 1 <= days <= 366:
            raise ValueError("Invalid plan or subscription duration")
        tenant = str(uuid.UUID(tenant)) if tenant else str(uuid.uuid4())
        now = time.time()
        token = "kurt_live_" + secrets.token_urlsafe(32)
        expires = now + days * 86400
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO tenants VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET plan=excluded.plan,active_until=excluded.active_until", (tenant, plan, expires))
            db.execute("INSERT INTO tokens(hash,tenant,expires) VALUES(?,?,?)", (self.digest(token), tenant, expires))
            db.commit()
        return tenant, token

    def revoke(self, tenant):
        with self.db() as db:
            db.execute("UPDATE tokens SET revoked=1 WHERE tenant=?", (tenant,))

    def revoke_token(self, token):
        """Revoke one session/device token without touching the tenant's
        other tokens — used by /v1/logout, unlike revoke() (whole tenant)."""
        with self.db() as db:
            db.execute("UPDATE tokens SET revoked=1 WHERE hash=?", (self.digest(token),))

    def issue_token(self, tenant, days=30):
        """Mint an additional token for an EXISTING tenant (no plan/active_until
        change) — used for login sessions, as opposed to grant() which also
        creates/updates the subscription itself."""
        now = time.time()
        with self.db() as db:
            row = db.execute("SELECT plan, active_until FROM tenants WHERE id=?", (tenant,)).fetchone()
            if row is None:
                raise Denied(401, "invalid_token")
            expires = min(now + days * 86400, row["active_until"])
            if expires <= now:
                raise Denied(403, "subscription_inactive")
            token = "kurt_live_" + secrets.token_urlsafe(32)
            db.execute("INSERT INTO tokens(hash,tenant,expires) VALUES(?,?,?)", (self.digest(token), tenant, expires))
            db.commit()
        return token

    def check_rate_limit(self, key, window_seconds, max_count):
        """Generic per-key sliding-window counter for unauthenticated actions
        (signup/login) that happen before any tenant/token exists — same
        bucketed-counter shape as reserve()'s per-tenant quotas, just keyed
        by an arbitrary caller-supplied string (e.g. 'signup:<client ip>')."""
        now = time.time()
        bucket = str(int(now // window_seconds))
        window = f"{window_seconds}:{bucket}"
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM auth_counters WHERE window<>? AND key=?", (window, key))
            count = db.execute("SELECT used FROM auth_counters WHERE key=? AND window=?", (key, window)).fetchone()
            if count and count[0] >= max_count:
                db.commit()
                raise Denied(429, "rate_limited")
            db.execute("INSERT INTO auth_counters VALUES(?,?,1) ON CONFLICT(key,window) DO UPDATE SET used=used+1", (key, window))
            db.commit()

    def create_account(self, email, password_hash, plan="trial", days=14):
        if self.account_by_email(email) is not None:
            raise Denied(409, "email_taken")
        tenant, _ = self.grant(plan, days)
        now = time.time()
        with self.db() as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO accounts(id,email,password_hash,tenant,created) VALUES(?,?,?,?,?)",
                           (str(uuid.uuid4()), email, password_hash, tenant, now))
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                raise Denied(409, "email_taken")
        return tenant

    def account_by_email(self, email):
        with self.db() as db:
            row = db.execute(
                "SELECT id, email, password_hash, tenant, mfa_enabled, mfa_secret FROM accounts WHERE email=?",
                (email,)).fetchone()
        return dict(row) if row else None

    def account_by_tenant(self, tenant):
        with self.db() as db:
            row = db.execute(
                "SELECT id, email, password_hash, tenant, mfa_enabled, mfa_secret FROM accounts WHERE tenant=?",
                (tenant,)).fetchone()
        return dict(row) if row else None

    def get_memory(self, tenant):
        with self.db() as db:
            row = db.execute("SELECT memory FROM accounts WHERE tenant=?", (tenant,)).fetchone()
        return (row["memory"] or "") if row else ""

    def set_memory(self, tenant, text):
        with self.db() as db:
            db.execute("UPDATE accounts SET memory=? WHERE tenant=?", (text, tenant))

    def set_composio_key(self, tenant, key, tools):
        """`tools` is the tool schema list probed once at save time (see
        kurt/saas/app.py's /v1/composio/key) -- cached rather than re-probed
        on every chat turn."""
        encrypted = self._fernet.encrypt(key.encode()).decode()
        with self.db() as db:
            db.execute("UPDATE accounts SET composio_key=?, composio_tools=? WHERE tenant=?",
                       (encrypted, json.dumps(tools), tenant))

    def get_composio_key(self, tenant):
        with self.db() as db:
            row = db.execute("SELECT composio_key FROM accounts WHERE tenant=?", (tenant,)).fetchone()
        if row is None or not row["composio_key"]:
            return None
        from cryptography.fernet import InvalidToken
        try:
            return self._fernet.decrypt(row["composio_key"].encode()).decode()
        except InvalidToken:
            # KURT_SAAS_SECRET_KEY rotated since this was saved -- the stored
            # value is unreadable, not a sign the tenant never connected.
            return None

    def get_composio_tools(self, tenant):
        with self.db() as db:
            row = db.execute("SELECT composio_tools FROM accounts WHERE tenant=?", (tenant,)).fetchone()
        return json.loads(row["composio_tools"]) if row and row["composio_tools"] else []

    def clear_composio_key(self, tenant):
        with self.db() as db:
            db.execute("UPDATE accounts SET composio_key=NULL, composio_tools=NULL WHERE tenant=?", (tenant,))

    def set_n8n_connection(self, tenant, url, token, tools):
        """Unlike Composio/Zapier, n8n has no single hosted gateway -- each
        tenant's own n8n instance exposes its own MCP Server Trigger URL
        (see kurt/saas/app.py's /v1/n8n/connect), so both the URL and the
        optional bearer token are tenant-supplied and stored here."""
        encrypted_token = self._fernet.encrypt(token.encode()).decode() if token else None
        with self.db() as db:
            db.execute("UPDATE accounts SET n8n_url=?, n8n_token=?, n8n_tools=? WHERE tenant=?",
                       (url, encrypted_token, json.dumps(tools), tenant))

    def get_n8n_connection(self, tenant):
        with self.db() as db:
            row = db.execute("SELECT n8n_url, n8n_token, n8n_tools FROM accounts WHERE tenant=?", (tenant,)).fetchone()
        if row is None or not row["n8n_url"]:
            return None
        token = None
        if row["n8n_token"]:
            from cryptography.fernet import InvalidToken
            try:
                token = self._fernet.decrypt(row["n8n_token"].encode()).decode()
            except InvalidToken:
                return None
        return {"url": row["n8n_url"], "token": token, "tools": json.loads(row["n8n_tools"] or "[]")}

    def clear_n8n(self, tenant):
        with self.db() as db:
            db.execute("UPDATE accounts SET n8n_url=NULL, n8n_token=NULL, n8n_tools=NULL WHERE tenant=?", (tenant,))

    def create_oauth_pending(self, tenant, state, code_verifier, ttl_seconds=600):
        """Bridges the gap between /v1/zapier/connect (authenticated, same
        tab) and /v1/zapier/callback (unauthenticated -- it's a redirect
        landing from mcp.zapier.com, where SameSite=Strict would drop the
        session cookie anyway). The state value itself is the only proof
        the callback has; Zapier echoes it back verbatim per the OAuth spec,
        same anti-CSRF role as the `state` param always plays."""
        now = time.time()
        with self.db() as db:
            db.execute("DELETE FROM oauth_pending WHERE expires<=?", (now,))
            db.execute("INSERT INTO oauth_pending VALUES(?,?,?,?,?)",
                       (state, tenant, code_verifier, now, now + ttl_seconds))

    def consume_oauth_pending(self, state):
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT tenant, code_verifier, expires FROM oauth_pending WHERE state=?", (state,)).fetchone()
            if row is None or row["expires"] <= now:
                db.rollback()
                return None
            db.execute("DELETE FROM oauth_pending WHERE state=?", (state,))
            db.commit()
        return row["tenant"], row["code_verifier"]

    def set_zapier_tokens(self, tenant, access_token, refresh_token, expires_at, tools):
        encrypted_access = self._fernet.encrypt(access_token.encode()).decode()
        encrypted_refresh = self._fernet.encrypt(refresh_token.encode()).decode() if refresh_token else None
        with self.db() as db:
            db.execute(
                "UPDATE accounts SET zapier_access_token=?, zapier_refresh_token=?, zapier_token_expires=?, zapier_tools=? WHERE tenant=?",
                (encrypted_access, encrypted_refresh, expires_at, json.dumps(tools), tenant))

    def get_zapier_tokens(self, tenant):
        from cryptography.fernet import InvalidToken
        with self.db() as db:
            row = db.execute(
                "SELECT zapier_access_token, zapier_refresh_token, zapier_token_expires, zapier_tools FROM accounts WHERE tenant=?",
                (tenant,)).fetchone()
        if row is None or not row["zapier_access_token"]:
            return None
        try:
            access_token = self._fernet.decrypt(row["zapier_access_token"].encode()).decode()
            refresh_token = (self._fernet.decrypt(row["zapier_refresh_token"].encode()).decode()
                             if row["zapier_refresh_token"] else None)
        except InvalidToken:
            return None  # KURT_SAAS_SECRET_KEY rotated since this was saved.
        return {"access_token": access_token, "refresh_token": refresh_token,
                "expires_at": row["zapier_token_expires"], "tools": json.loads(row["zapier_tools"] or "[]")}

    def clear_zapier(self, tenant):
        with self.db() as db:
            db.execute(
                "UPDATE accounts SET zapier_access_token=NULL, zapier_refresh_token=NULL, zapier_token_expires=NULL, zapier_tools=NULL WHERE tenant=?",
                (tenant,))

    def begin_mfa_enrollment(self, tenant, secret):
        """Stash a not-yet-active secret; a later confirm_mfa_enrollment()
        call (proving the caller's authenticator app has it) promotes it to
        mfa_secret. Overwrites any prior pending secret (e.g. an abandoned
        enrollment, or re-scanning the QR code)."""
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("UPDATE accounts SET mfa_pending_secret=? WHERE tenant=?", (secret, tenant))
            if cursor.rowcount == 0:
                db.rollback()
                raise Denied(404, "account_not_found")
            db.commit()

    def mfa_pending_secret(self, tenant):
        with self.db() as db:
            row = db.execute("SELECT mfa_pending_secret FROM accounts WHERE tenant=?", (tenant,)).fetchone()
        if row is None or not row["mfa_pending_secret"]:
            raise Denied(400, "mfa_not_pending")
        return row["mfa_pending_secret"]

    def enable_mfa(self, tenant, backup_code_hashes):
        """Promote the pending secret (set by begin_mfa_enrollment) to
        active and store the one-time backup-code hashes. No-op guard:
        requires a pending secret to exist, so a caller can't accidentally
        re-enable with a stale/already-consumed secret."""
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                """UPDATE accounts SET mfa_secret=mfa_pending_secret, mfa_enabled=1,
                   mfa_pending_secret=NULL, mfa_backup_codes=?
                   WHERE tenant=? AND mfa_pending_secret IS NOT NULL""",
                (json.dumps(backup_code_hashes), tenant))
            if cursor.rowcount == 0:
                db.rollback()
                raise Denied(400, "mfa_not_pending")
            db.commit()

    def disable_mfa(self, tenant):
        with self.db() as db:
            db.execute(
                "UPDATE accounts SET mfa_enabled=0, mfa_secret=NULL, mfa_pending_secret=NULL, mfa_backup_codes=NULL WHERE tenant=?",
                (tenant,))

    def consume_backup_code(self, tenant, code_hash):
        """Single-use: a matching hash is immediately removed from the
        stored list, same spirit as consume_pairing_code()."""
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT mfa_backup_codes FROM accounts WHERE tenant=?", (tenant,)).fetchone()
            codes = json.loads(row["mfa_backup_codes"]) if row and row["mfa_backup_codes"] else []
            if code_hash not in codes:
                db.rollback()
                return False
            codes.remove(code_hash)
            db.execute("UPDATE accounts SET mfa_backup_codes=? WHERE tenant=?", (json.dumps(codes), tenant))
            db.commit()
            return True

    def _identity(self, db, token):
        if not isinstance(token, str) or not 40 <= len(token) <= 100:
            raise Denied(401, "invalid_token")
        row = db.execute('''SELECT t.id,t.plan,t.active_until,k.expires,k.revoked FROM tokens k
                           JOIN tenants t ON t.id=k.tenant WHERE k.hash=?''', (self.digest(token),)).fetchone()
        if row is None or row["revoked"] or row["expires"] <= time.time():
            raise Denied(401, "invalid_token")
        return dict(row)

    def identity(self, token):
        with self.db() as db:
            row = self._identity(db, token)
        return {k: row[k] for k in ("id", "plan", "active_until")}

    def conversation(self, thread_id):
        with self.db() as db:
            row = db.execute("SELECT messages FROM conversations WHERE tenant=?", (thread_id,)).fetchone()
        return json.loads(row["messages"]) if row else []

    def _ensure_default_thread(self, db, tenant):
        """The legacy singular `/v1/conversation` (CLI/mobile/extension,
        and web before multi-thread history) is thread id == tenant id —
        same `conversations` row, now also surfaced in `threads` for listing.
        Lazily materialized so existing accounts need no migration pass."""
        # updated=0 (not "now"): a lazily-materialized default thread with no
        # recorded activity should sort as the oldest/least-recent thread,
        # not jump to the top of the list just because list_threads() ran.
        # A real message through finish() immediately re-stamps it to "now".
        db.execute(
            "INSERT INTO threads(id,tenant,title,created,updated) VALUES(?,?,?,?,0) ON CONFLICT(id) DO NOTHING",
            (tenant, tenant, DEFAULT_THREAD_TITLE, time.time()))

    def list_threads(self, tenant):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._ensure_default_thread(db, tenant)
            db.commit()
            rows = db.execute(
                "SELECT id, title, created, updated FROM threads WHERE tenant=? ORDER BY updated DESC",
                (tenant,)).fetchall()
        return [dict(row) for row in rows]

    def create_thread(self, tenant, title=""):
        thread_id = str(uuid.uuid4())
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO threads(id,tenant,title,created,updated) VALUES(?,?,?,?,?)",
                       (thread_id, tenant, title.strip() or NEW_THREAD_TITLE, now, now))
            db.commit()
        return thread_id

    def check_thread_access(self, tenant, thread_id):
        """The default thread always exists conceptually (it's just the
        legacy per-tenant conversation); any other id must have a matching
        `threads` row owned by this tenant."""
        with self.db() as db:
            if thread_id == tenant:
                db.execute("BEGIN IMMEDIATE")
                self._ensure_default_thread(db, tenant)
                db.commit()
                return
            row = db.execute("SELECT 1 FROM threads WHERE id=? AND tenant=?", (thread_id, tenant)).fetchone()
        if row is None:
            raise Denied(404, "thread_not_found")

    def rename_thread(self, tenant, thread_id, title):
        if not title:
            raise ValueError("Invalid thread title")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if thread_id == tenant:
                self._ensure_default_thread(db, tenant)
            cursor = db.execute("UPDATE threads SET title=? WHERE id=? AND tenant=?", (title, thread_id, tenant))
            if cursor.rowcount == 0:
                db.rollback()
                raise Denied(404, "thread_not_found")
            db.commit()

    def delete_thread(self, tenant, thread_id):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("DELETE FROM threads WHERE id=? AND tenant=?", (thread_id, tenant))
            db.execute("DELETE FROM conversations WHERE tenant=?", (thread_id,))
            if cursor.rowcount == 0 and thread_id != tenant:
                db.rollback()
                raise Denied(404, "thread_not_found")
            db.commit()

    def reserve(self, token, action, *, shared=False):
        if action not in ("chat", "native"):
            raise Denied(403, "capability_not_allowed")
        now = time.time()
        lease = str(uuid.uuid4())
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = self._identity(db, token)
                if row["active_until"] <= now or row["plan"] not in PLANS:
                    raise Denied(403, "subscription_inactive")
                limits = PLANS[row["plan"]]
                db.execute("DELETE FROM leases WHERE expires<=?", (now,))
                db.execute("DELETE FROM counters WHERE window LIKE 'd:%' AND CAST(substr(window,3) AS INTEGER)<?", (int(now//86400)-2,))
                # Minute/day counters have separate prefixes; prune explicitly below.
                db.execute("DELETE FROM counters WHERE window LIKE 'm:%' AND CAST(substr(window,3) AS INTEGER)<?", (int(now//60)-2,))
                active = db.execute("SELECT COUNT(*) FROM leases WHERE tenant=?", (row["id"],)).fetchone()[0]
                total = db.execute("SELECT COUNT(*) FROM leases").fetchone()[0]
                if active >= (1 if shared else limits["concurrent"]) or total >= 16:
                    raise Denied(429, "concurrency_limit")
                windows = ((f"d:{int(now//86400)}", limits["daily"]), (f"m:{int(now//60)}", limits["minute"]))
                for window, maximum in windows:
                    count = db.execute("SELECT used FROM counters WHERE tenant=? AND window=?", (row["id"], window)).fetchone()
                    if count and count[0] >= maximum:
                        raise Denied(429, "quota_exceeded")
                for window, _ in windows:
                    db.execute("INSERT INTO counters VALUES(?,?,1) ON CONFLICT(tenant,window) DO UPDATE SET used=used+1", (row["id"], window))
                db.execute("INSERT INTO leases VALUES(?,?,?)", (lease, row["id"], now+300))
                db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (lease, row["id"], action, "started", now))
                db.commit()
            except Exception:
                db.rollback()
                raise
        return row["id"], lease

    def create_pairing_code(self, tenant, ttl_seconds=120):
        """One-time, short-lived code a user types into `kurt cloud pair` to
        prove they also control the CLI session, without a second login."""
        now = time.time()
        with self.db() as db:
            db.execute("DELETE FROM pairing_codes WHERE expires<=?", (now,))
            for _ in range(5):
                code = f"{secrets.randbelow(1_000_000):06d}"
                try:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("INSERT INTO pairing_codes VALUES(?,?,?,?,0)", (code, tenant, now, now + ttl_seconds))
                    db.commit()
                    return code
                except sqlite3.IntegrityError:
                    db.rollback()
            raise Denied(500, "pair_code_unavailable")

    def consume_pairing_code(self, code):
        """Single-use exchange: a valid code proves tenant ownership and is
        immediately burned, same spirit as an OAuth device-flow code."""
        if not isinstance(code, str) or not code.isdigit() or len(code) != 6:
            raise Denied(400, "invalid_pair_code")
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT tenant, expires, consumed FROM pairing_codes WHERE code=?", (code,)).fetchone()
            if row is None or row["consumed"] or row["expires"] <= now:
                db.rollback()
                raise Denied(400, "invalid_pair_code")
            db.execute("UPDATE pairing_codes SET consumed=1 WHERE code=?", (code,))
            db.commit()
        return row["tenant"]

    def register_device(self, tenant, label, days=30):
        """Mint a device-scoped token (same kurt_live_/hash shape as
        issue_token) tied to a new `devices` row via tokens.device_id."""
        if not isinstance(label, str) or not 1 <= len(label) <= 80:
            raise ValueError("Invalid device label")
        now = time.time()
        with self.db() as db:
            row = db.execute("SELECT active_until FROM tenants WHERE id=?", (tenant,)).fetchone()
            if row is None:
                raise Denied(401, "invalid_token")
            expires = min(now + days * 86400, row["active_until"])
            if expires <= now:
                raise Denied(403, "subscription_inactive")
            device_id = str(uuid.uuid4())
            token = "kurt_live_" + secrets.token_urlsafe(32)
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO devices VALUES(?,?,?,?,?,0)", (device_id, tenant, label, now, now))
            db.execute("INSERT INTO tokens(hash,tenant,expires,device_id) VALUES(?,?,?,?)",
                       (self.digest(token), tenant, expires, device_id))
            db.commit()
        return device_id, token

    def list_devices(self, tenant):
        with self.db() as db:
            rows = db.execute(
                "SELECT id, label, created, last_seen FROM devices WHERE tenant=? AND revoked=0 ORDER BY created",
                (tenant,)).fetchall()
        return [dict(row) for row in rows]

    def revoke_device(self, tenant, device_id):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT 1 FROM devices WHERE id=? AND tenant=? AND revoked=0", (device_id, tenant)).fetchone()
            if row is None:
                db.rollback()
                raise Denied(404, "device_not_found")
            db.execute("UPDATE devices SET revoked=1 WHERE id=?", (device_id,))
            db.execute("UPDATE tokens SET revoked=1 WHERE device_id=?", (device_id,))
            db.commit()

    def device_identity(self, token):
        """Like identity(), but requires the token to be device-scoped and
        its device to still be paired; returns device_id alongside tenant."""
        with self.db() as db:
            row = self._identity(db, token)
            device = db.execute("SELECT device_id FROM tokens WHERE hash=?", (self.digest(token),)).fetchone()
            device_id = device["device_id"] if device else None
            if not device_id:
                raise Denied(401, "invalid_token")
            active = db.execute("SELECT 1 FROM devices WHERE id=? AND revoked=0", (device_id,)).fetchone()
            if active is None:
                raise Denied(401, "invalid_token")
            db.execute("UPDATE devices SET last_seen=? WHERE id=?", (time.time(), device_id))
        return {"id": row["id"], "plan": row["plan"], "active_until": row["active_until"], "device_id": device_id}

    def enqueue_action(self, tenant, device_id, task):
        if not isinstance(task, str) or not 1 <= len(task) <= 2000:
            raise ValueError("Invalid device action task")
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            owned = db.execute("SELECT 1 FROM devices WHERE id=? AND tenant=? AND revoked=0", (device_id, tenant)).fetchone()
            if owned is None:
                db.rollback()
                raise Denied(404, "device_not_found")
            pending = db.execute(
                "SELECT 1 FROM device_actions WHERE device_id=? AND status IN ('pending','running')", (device_id,)).fetchone()
            if pending is not None:
                db.rollback()
                raise Denied(409, "device_busy")
            action_id = str(uuid.uuid4())
            db.execute("INSERT INTO device_actions VALUES(?,?,?,?,'pending',NULL,?,?)",
                       (action_id, tenant, device_id, task, now, now))
            db.commit()
        return action_id

    def claim_pending_action(self, device_id):
        """Atomically claim (mark 'running') the oldest pending action for
        this device, or return None — called by the CLI's long-poll loop."""
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id, task FROM device_actions WHERE device_id=? AND status='pending' ORDER BY created LIMIT 1",
                (device_id,)).fetchone()
            if row is None:
                db.rollback()
                return None
            db.execute("UPDATE device_actions SET status='running', updated=? WHERE id=?", (now, row["id"]))
            db.commit()
        return {"id": row["id"], "task": row["task"]}

    def record_action_result(self, device_id, action_id, status, result):
        if status not in ("done", "error"):
            raise ValueError("Invalid device action result status")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                "UPDATE device_actions SET status=?, result=?, updated=? WHERE id=? AND device_id=? AND status='running'",
                (status, json.dumps(result, ensure_ascii=False), time.time(), action_id, device_id))
            if cursor.rowcount == 0:
                db.rollback()
                raise Denied(404, "action_not_found")
            db.commit()

    def get_action(self, tenant, action_id):
        with self.db() as db:
            row = db.execute(
                "SELECT id, device_id, task, status, result, created, updated FROM device_actions WHERE id=? AND tenant=?",
                (action_id, tenant)).fetchone()
        if row is None:
            raise Denied(404, "action_not_found")
        result = dict(row)
        if result["result"] is not None:
            result["result"] = json.loads(result["result"])
        return result

    def finish(self, tenant, lease, status, *, conversation=None, thread_id=None):
        if status not in ("completed", "failed"):
            raise ValueError("Invalid audit status")
        row_key = thread_id or tenant
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if status == "completed" and conversation is not None:
                active = db.execute("SELECT 1 FROM leases WHERE id=? AND tenant=? AND expires>?",
                                    (lease, tenant, time.time())).fetchone()
                if not active:
                    raise Denied(409, "conversation_lease_expired")
                had_messages = db.execute("SELECT 1 FROM conversations WHERE tenant=?", (row_key,)).fetchone() is not None
                db.execute(
                    "INSERT INTO conversations VALUES(?,?) ON CONFLICT(tenant) DO UPDATE SET messages=excluded.messages",
                    (row_key, json.dumps(conversation, ensure_ascii=False)),
                )
                self._ensure_default_thread(db, tenant) if row_key == tenant else None
                now = time.time()
                # Auto-title a still-untitled thread from its first user turn,
                # same spirit as Claude/ChatGPT's first-message thread naming.
                if not had_messages and conversation:
                    first_user = next((m["content"] for m in conversation if m["role"] == "user"), "")
                    title = first_user.strip()[:60] or NEW_THREAD_TITLE
                    db.execute("UPDATE threads SET title=?, updated=? WHERE id=? AND title IN (?,?)",
                               (title, now, row_key, DEFAULT_THREAD_TITLE, NEW_THREAD_TITLE))
                else:
                    db.execute("UPDATE threads SET updated=? WHERE id=?", (now, row_key))
            db.execute("DELETE FROM leases WHERE id=? AND tenant=?", (lease, tenant))
            db.execute("UPDATE audit SET status=? WHERE id=? AND tenant=?", (status, lease, tenant))
            db.commit()
