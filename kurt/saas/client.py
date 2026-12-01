"""Shared hosted API client for CLI, desktop and mobile adapters.

Clients carry a revocable Kurt device token, never a platform provider API key.
No automatic upload, local file execution or server-selected desktop action.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import httpx

from kurt.utils.env_loader import KURT_DIR
from kurt.utils.security import require_secure_endpoint, write_private_text
from .protocol import MAX_BODY, MAX_OUTPUT, scrub

SESSION_PATH = KURT_DIR / "cloud-session.kurt-token"


def cloud_origin(url):
    require_secure_endpoint(url)
    parsed = urlsplit(url)
    if parsed.query or parsed.path not in ("", "/"):
        raise ValueError("Cloud URL must be an origin without a path or query")
    return url.rstrip("/")


class CloudRequestError(RuntimeError):
    def __init__(self, status, code=None):
        self.status = status
        self.code = code
        super().__init__(f"Hosted request failed (HTTP {status})" + (f": {code}" if code else ""))


def _request_json(origin, route, payload=None, token=None):
    raw = json.dumps(payload, allow_nan=False).encode() if payload is not None else None
    if raw is not None and len(raw) > MAX_BODY:
        raise ValueError("Request too large")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    timeout = 270 if route == "/v1/conversation" and payload is not None else 120
    with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        with client.stream("POST" if payload is not None else "GET", origin + route,
                           content=raw, headers=headers) as response:
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_OUTPUT:
                    raise ValueError("Response too large")
            if response.status_code != 200:
                code = None
                try:
                    parsed = json.loads(data)
                    if isinstance(parsed, dict):
                        code = parsed.get("error")
                except ValueError:
                    pass
                raise CloudRequestError(response.status_code, code)
    return json.loads(data)


class CloudClient:
    def __init__(self, url, token):
        self.url = cloud_origin(url)
        if not isinstance(token, str) or not token.startswith("kurt_live_"):
            raise ValueError("A Kurt device token is required")
        self._token = token

    @classmethod
    def login(cls, url, email, password, mfa_code=None):
        origin = cloud_origin(url)
        payload = {"email": email, "password": password, "client": "bearer"}
        if mfa_code:
            payload["mfa_code"] = mfa_code
        data = _request_json(origin, "/v1/login", payload)
        if not isinstance(data, dict) or not isinstance(data.get("tenant"), dict):
            raise ValueError("Invalid hosted account response")
        return cls(origin, data.get("token")), scrub(data["tenant"], (password, data["token"]))

    def request(self, route, payload=None):
        from kurt.billing.client import active
        if active() and payload is not None and route in ("/v1/chat", "/v1/conversation"):
            from kurt.billing import WalletError
            raise WalletError('legacy_cloud_chat_not_metered_use_wallet_routed_chat',403)
        if route not in ("/v1/me", "/v1/chat", "/v1/conversation", "/v1/native/run",
                          "/v1/mfa/status", "/v1/mfa/enroll", "/v1/mfa/confirm", "/v1/mfa/disable"):
            raise ValueError("Unknown hosted route")
        return scrub(_request_json(self.url, route, payload, self._token), (self._token,))

    def save(self):
        write_private_text(SESSION_PATH, json.dumps({"url": self.url, "token": self._token}) + "\n")

    def revoke(self):
        _request_json(self.url, "/v1/logout", {}, self._token)


def _saved_session():
    data = json.loads(SESSION_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid saved cloud session")
    return CloudClient(data.get("url"), data.get("token"))


def from_env():
    url = os.environ.get("KURT_CLOUD_URL")
    token = os.environ.get("KURT_CLOUD_TOKEN")
    if token:
        return CloudClient(url or "", token)
    session = _saved_session()
    if url and cloud_origin(url) != session.url:
        raise ValueError("Log in to the configured hosted origin before using it")
    return session


def register_commands(app):
    import typer
    cloud = typer.Typer(help="Use a hosted Kurt subscription; provider keys stay on the server.")
    app.add_typer(cloud, name="cloud")

    def emit(callback):
        try:
            typer.echo(json.dumps(callback(), ensure_ascii=False))
        except CloudRequestError as exc:
            if exc.status == 401:
                message = "Cloud sign-in required. Check your credentials or run kurt cloud login again."
            elif exc.status == 503:
                message = "This capability is unavailable on the hosted Kurt server."
            else:
                message = str(exc)
            typer.echo(message, err=True)
            raise typer.Exit(1)
        except (ValueError, RuntimeError, OSError, httpx.HTTPError):
            typer.echo("Cloud request failed. Check the endpoint, token, subscription and server availability.", err=True)
            raise typer.Exit(1)

    @cloud.command("login")
    def login(url: str = typer.Option(None, "--url"), email: str = typer.Option(None, "--email")):
        """Sign in with the same account used by the hosted Kurt app."""
        def request():
            origin = cloud_origin(url or os.environ.get("KURT_CLOUD_URL") or typer.prompt("Kurt HTTPS URL"))
            account = email or typer.prompt("Email")
            password = typer.prompt("Password", hide_input=True)
            try:
                session, tenant = CloudClient.login(origin, account, password)
            except CloudRequestError as exc:
                if exc.status == 401 and exc.code == "mfa_required":
                    code = typer.prompt("2FA code (or backup code)")
                    session, tenant = CloudClient.login(origin, account, password, mfa_code=code)
                else:
                    raise
            session.save()
            return {"status": "signed_in", "tenant": tenant}
        emit(request)

    mfa = typer.Typer(help="Manage two-factor authentication (TOTP) for your Kurt account")
    cloud.add_typer(mfa, name="mfa")

    @mfa.command("enable")
    def mfa_enable():
        """Start TOTP enrollment: add the printed secret to an authenticator
        app (Google Authenticator, Authy, 1Password, ...), then confirm with
        the 6-digit code it generates."""
        def request():
            session = from_env()
            enrollment = session.request("/v1/mfa/enroll", {})
            typer.echo(f"Secret (manual entry): {enrollment['secret']}")
            typer.echo(f"Or add this URI to your authenticator app: {enrollment['otpauth_uri']}")
            code = typer.prompt("Enter the 6-digit code from your app to confirm")
            confirmation = session.request("/v1/mfa/confirm", {"code": code})
            typer.echo("Save these one-time backup codes somewhere safe — each works once if you lose your device:")
            for backup_code in confirmation["backup_codes"]:
                typer.echo(f"  {backup_code}")
            return {"status": confirmation["status"]}
        emit(request)

    @mfa.command("disable")
    def mfa_disable():
        """Turn off two-factor authentication for this account."""
        def request():
            session = from_env()
            code = typer.prompt("Enter a current 2FA code or backup code to confirm disabling")
            return session.request("/v1/mfa/disable", {"code": code})
        emit(request)

    @mfa.command("status")
    def mfa_status():
        """Check whether two-factor authentication is enabled."""
        emit(lambda: from_env().request("/v1/mfa/status"))

    @cloud.command("logout")
    def logout():
        """Revoke the saved CLI session on this device."""
        def request():
            session = _saved_session()
            session.revoke()
            SESSION_PATH.unlink(missing_ok=True)
            return {"status": "logged_out"}
        emit(request)

    @cloud.command("status")
    def status():
        """Check the account for the saved or explicitly configured session."""
        emit(lambda: from_env().request("/v1/me"))

    @cloud.command("ask")
    def ask(prompt: str, stateless: bool = typer.Option(False, "--stateless")):
        """Send a message to the same account conversation used by Kurt web."""
        if stateless:
            emit(lambda: from_env().request("/v1/chat", {"messages": [{"role": "user", "content": prompt}]}))
        else:
            def request():
                response = from_env().request("/v1/conversation", {"prompt": prompt})
                return {"request_id": response["request_id"], "result": response["result"]}
            emit(request)

    @cloud.command("history")
    def history():
        """Read the recent conversation shared with Kurt web."""
        emit(lambda: from_env().request("/v1/conversation"))

    @cloud.command("run")
    def run(capability_id: str, input_path: Path = typer.Option(..., "--input")):
        """Explicitly upload CSV/JSON records for an isolated native recipe job."""
        def request():
            from kurt.capabilities.engine import load_rows
            return from_env().request("/v1/native/run", {"capability_id":capability_id,"rows":load_rows(input_path)})
        emit(request)

    @cloud.command("pair")
    def pair(code: str, url: str = typer.Option(None, "--url"), label: str = typer.Option(None, "--label")):
        """Pair this machine with a code shown on Kurt Web, so Web can dispatch
        a restricted set of actions (open an app/URL, sandboxed shell/code/file
        tools -- see kurt/capabilities/bridge.py's REMOTE_TOOLS) to run here via
        `kurt cloud listen`. No separate login is required -- the code is the
        proof of account ownership."""
        from . import device_agent
        def request():
            import platform
            origin = cloud_origin(url or os.environ.get("KURT_CLOUD_URL") or typer.prompt("Kurt HTTPS URL"))
            device_label = label or f"CLI on {platform.node() or 'this device'}"
            data = _request_json(origin, "/v1/devices/pair", {"code": code, "label": device_label})
            device_agent.save_device_session(origin, data["device_id"], data["token"])
            return {"status": "paired", "device_id": data["device_id"], "label": device_label}
        emit(request)

    @cloud.command("listen")
    def listen():
        """Wait for actions dispatched from Kurt Web to this paired device
        and run each one through the restricted remote tool set (see
        kurt/capabilities/bridge.py's REMOTE_TOOLS). Ctrl+C to stop; run
        `kurt cloud pair <code>` first if not yet paired."""
        from kurt.utils.env_loader import load_env
        from . import device_agent
        load_env()  # Local provider keys (Groq/OpenRouter) for the restricted executor.
        try:
            url, token = device_agent.load_device_session()
        except (OSError, ValueError):
            typer.echo("Not paired on this device. Run: kurt cloud pair <code>", err=True)
            raise typer.Exit(1)
        def on_event(status, action, result=None):
            if status == "received":
                typer.echo(f"-> {action['task']}")
            else:
                typer.echo(f"<- {status}: {json.dumps(result, ensure_ascii=False)}")
        typer.echo("Listening for actions from Kurt Web. Ctrl+C to stop.")
        try:
            device_agent.listen(url, token, on_event=on_event)
        except KeyboardInterrupt:
            typer.echo("\nStopped.")
        except CloudRequestError as exc:
            if exc.status == 401:
                typer.echo("Device session is no longer valid. Pair again: kurt cloud pair <code>", err=True)
            else:
                typer.echo(str(exc), err=True)
            raise typer.Exit(1)
