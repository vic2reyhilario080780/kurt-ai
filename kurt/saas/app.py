"""Small ASGI API for all clients. No desktop imports or shared chat history.

Billing/SSO, distributed queues and production provisioning are intentionally
not simulated. The operator-owned Store provides the entitlement boundary.
"""
import asyncio
import json
import os
from pathlib import Path
import re
import secrets
import time
import uuid

from . import iap, iap_apple, iap_google, iap_huawei
from .auth import hash_password, valid_email, valid_password, verify_password
from .gateway import GroqGateway, HostedAutoGateway, ProviderUnavailable
from .media import HostedMedia
from .protocol import (MAX_BODY, MAX_OUTPUT, catalog_request, chat_request, composio_connect_request,
                        composio_key_request, composio_toolkit_search_request, connector_request, decode,
                        device_action_request, memory_request, mfa_code_request, n8n_connect_request,
                        native_request, pair_request, recent_chat, scrub, thread_title_request)
from .runner import IsolatedRunner, WorkerUnavailable
from .store import Denied, Store
from .totp import generate_secret, provisioning_uri, verify_totp

MFA_BACKUP_CODES = 8


def _mfa_code_ok(store, tenant, mfa_secret, code):
    """A TOTP code or an unused backup code, either proves the second
    factor. Backup codes are normalized to digits-only so the UI's
    "12345-67890" display format and a bare "1234567890" paste both work."""
    digits_only = re.sub(r"\D", "", code)
    if verify_totp(mfa_secret, digits_only):
        return True
    return store.consume_backup_code(tenant, Store.digest(digits_only))

DEVICE_POLL_SECONDS = 25

IAP_ERRORS = (iap.IAPVerificationError, iap_apple.IAPVerificationError, iap_google.IAPVerificationError, iap_huawei.IAPVerificationError)

SESSION_COOKIE = "kurt_session"
SESSION_DAYS = 30


class App:
    def __init__(self, store, gateway=None, runner=None, require_https=True, allowed_origin=None, iap_config=None,
                 media=None, zapier_client_id=None, zapier_redirect_uri=None):
        self.store, self.gateway, self.runner = store, gateway, runner
        self.require_https = require_https
        # Explicit single origin only (never "*") — required for
        # Access-Control-Allow-Credentials with cookie-based web sessions.
        self.allowed_origin = allowed_origin
        # {"apple": {"trusted_root_der": bytes}, "google": {"service_account": dict, "package_name": str},
        #  "huawei": {"client_id": str, "client_secret": str}} — each key present only when that
        # provider is configured; see create_app()'s env vars and kurt/saas/iap_*.py.
        self.iap_config = iap_config or {}
        self.media = media
        # Kurt Web's own Dynamic Client Registration with Zapier's MCP OAuth
        # server (see kurt/saas/zapier_oauth.py) -- server config, not a
        # per-tenant secret. Zapier itself (a tenant connecting) is unavailable
        # without both set.
        self._zapier_client_id = zapier_client_id
        self._zapier_redirect_uri = zapier_redirect_uri
        self._jobs = set()

    async def _read_json(self, receive, headers):
        if headers.get(b"content-type", b"").split(b";",1)[0].strip().lower() != b"application/json":
            raise Denied(415, "json_required")
        if int(headers.get(b"content-length", b"0")) > MAX_BODY:
            raise Denied(413, "request_too_large")
        raw = bytearray()
        async def body():
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    raise Denied(400, "request_disconnected")
                if message["type"] != "http.request":
                    raise Denied(400, "invalid_request")
                raw.extend(message.get("body", b""))
                if len(raw) > MAX_BODY:
                    raise Denied(413, "request_too_large")
                if not message.get("more_body", False):
                    return
        await asyncio.wait_for(body(), 10)
        return decode(raw)

    async def _mcp_connections_for(self, tenant):
        """Every bring-your-own MCP gateway this tenant has connected,
        in the shape NativeToolRouter expects. Refreshes an expired Zapier
        access token transparently (Composio's consumer key doesn't expire)."""
        connections = []
        composio_key = self.store.get_composio_key(tenant)
        if composio_key:
            from kurt.core.mcp_client import COMPOSIO_MCP_URL
            connections.append({"name": "composio", "url": COMPOSIO_MCP_URL,
                                "headers": {"x-consumer-api-key": composio_key},
                                "tools": self.store.get_composio_tools(tenant)})
        zapier = self.store.get_zapier_tokens(tenant)
        if zapier:
            access_token = zapier["access_token"]
            if zapier["expires_at"] and zapier["expires_at"] <= time.time() + 60:
                if not zapier["refresh_token"]:
                    self.store.clear_zapier(tenant)
                    zapier = None
                else:
                    from . import zapier_oauth
                    try:
                        refreshed = await zapier_oauth.refresh_access_token(self._zapier_client_id, zapier["refresh_token"])
                    except zapier_oauth.ZapierOAuthError:
                        self.store.clear_zapier(tenant)
                        zapier = None
                    else:
                        access_token = refreshed["access_token"]
                        expires_at = time.time() + refreshed.get("expires_in", 3600)
                        self.store.set_zapier_tokens(tenant, access_token, refreshed.get("refresh_token", zapier["refresh_token"]),
                                                     expires_at, zapier["tools"])
            if zapier:
                from . import zapier_oauth
                connections.append({"name": "zapier", "url": zapier_oauth.MCP_URL,
                                    "headers": {"Authorization": f"Bearer {access_token}"},
                                    "tools": zapier["tools"]})
        n8n = self.store.get_n8n_connection(tenant)
        if n8n:
            connections.append({"name": "n8n", "url": n8n["url"],
                                "headers": {"Authorization": f"Bearer {n8n['token']}"} if n8n["token"] else {},
                                "tools": n8n["tools"]})
        return connections

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                event = await receive()
                if event["type"] == "lifespan.startup":
                    await send({"type":"lifespan.startup.complete"})
                elif event["type"] == "lifespan.shutdown":
                    await send({"type":"lifespan.shutdown.complete"}); return
            return
        if scope["type"] != "http":
            return
        request_id = str(uuid.uuid4())
        status, result = 500, {"error":"internal_error"}
        token = ""
        set_cookie = None
        cors_headers = []
        try:
            path, method = scope.get("path"), scope.get("method")
            # Zapier's OAuth redirect lands here with ?code&state -- the only
            # route that needs a query string; everything else keeps the
            # blanket rejection (no client-selected path/query tricks).
            is_zapier_callback = path == "/v1/zapier/callback" and method == "GET"
            if scope.get("query_string") and not is_zapier_callback:
                raise Denied(400, "query_parameters_not_supported")
            if path == "/health" and method == "GET":
                status, result = 200, {"status":"ok", "version":1}
            else:
                if self.require_https and scope.get("scheme") != "https":
                    raise Denied(400, "https_required")
                headers = {}
                for key,value in scope.get("headers", []):
                    key = key.lower()
                    if key in headers and key in (b"authorization", b"content-type", b"content-length"):
                        raise Denied(400, "duplicate_header")
                    headers[key] = value
                origin = headers.get(b"origin", b"").decode("ascii")
                if self.allowed_origin and origin == self.allowed_origin:
                    cors_headers = [
                        (b"access-control-allow-origin", origin.encode()),
                        (b"access-control-allow-credentials", b"true"),
                        (b"vary", b"Origin"),
                    ]
                if method == "OPTIONS":
                    # Preflight only makes sense for an origin we actually
                    # allow; otherwise behave like any other unknown route.
                    if not cors_headers:
                        raise Denied(404, "not_found")
                    cors_headers.append((b"access-control-allow-methods", b"GET, POST, DELETE, OPTIONS"))
                    cors_headers.append((b"access-control-allow-headers", b"authorization, content-type"))
                    status, result = 204, None
                elif path == "/v1/signup" and method == "POST":
                    data = await self._read_json(receive, headers)
                    if not {"email", "password"} <= set(data) <= {"email", "password", "client"} \
                            or data.get("client", "cookie") not in ("cookie", "bearer") \
                            or not valid_email(data["email"]) or not valid_password(data["password"]):
                        raise Denied(400, "invalid_signup")
                    self.store.check_rate_limit("signup:" + _client_ip(scope), 3600, 20)
                    tenant = self.store.create_account(data["email"], hash_password(data["password"]))
                    token = self.store.issue_token(tenant, SESSION_DAYS)
                    set_cookie, status, result = _issue_session(self.store, token, data.get("client", "cookie"))
                elif path == "/v1/login" and method == "POST":
                    data = await self._read_json(receive, headers)
                    if not {"email", "password"} <= set(data) <= {"email", "password", "client", "mfa_code"} \
                            or data.get("client", "cookie") not in ("cookie", "bearer") \
                            or ("mfa_code" in data and not isinstance(data["mfa_code"], str)):
                        raise Denied(400, "invalid_login")
                    self.store.check_rate_limit("login:" + _client_ip(scope), 300, 30)
                    account = self.store.account_by_email(data["email"]) if valid_email(data["email"]) else None
                    if account is None or not verify_password(data["password"], account["password_hash"]):
                        raise Denied(401, "invalid_credentials")
                    if account["mfa_enabled"]:
                        code = data.get("mfa_code")
                        if not code:
                            raise Denied(401, "mfa_required")
                        if not _mfa_code_ok(self.store, account["tenant"], account["mfa_secret"], code):
                            raise Denied(401, "mfa_invalid")
                    token = self.store.issue_token(account["tenant"], SESSION_DAYS)
                    set_cookie, status, result = _issue_session(self.store, token, data.get("client", "cookie"))
                elif path == "/v1/logout" and method == "POST":
                    existing = _extract_token(headers)
                    if existing:
                        self.store.revoke_token(existing)
                    set_cookie = _session_cookie("", 0)
                    status, result = 200, {"status": "logged_out"}
                elif path == "/v1/devices/pair" and method == "POST":
                    # No tenant token yet — the one-time code IS the proof of
                    # ownership, same spirit as an OAuth device-flow exchange.
                    self.store.check_rate_limit("pair:" + _client_ip(scope), 300, 20)
                    data = pair_request(await self._read_json(receive, headers))
                    tenant = self.store.consume_pairing_code(data["code"])
                    device_id, device_token = self.store.register_device(tenant, data["label"])
                    status, result = 200, {"device_id": device_id, "token": device_token}
                elif is_zapier_callback:
                    # No session cookie here on purpose: this is a browser
                    # redirect landing from mcp.zapier.com, not a same-site
                    # request, so SameSite=Strict would drop it anyway. The
                    # one-time `state` (consumed below) is the only identity
                    # proof needed, same spirit as the pairing code above.
                    self.store.check_rate_limit("zapier-callback:" + _client_ip(scope), 300, 30)
                    from urllib.parse import parse_qs
                    query = parse_qs(scope.get("query_string", b"").decode())
                    error = (query.get("error") or [None])[0]
                    code = (query.get("code") or [None])[0]
                    state = (query.get("state") or [None])[0]
                    if error:
                        status, result = 400, {"error": "zapier_authorization_denied"}
                    elif not code or not state:
                        raise Denied(400, "invalid_zapier_callback")
                    else:
                        pending = self.store.consume_oauth_pending(state)
                        if pending is None:
                            raise Denied(400, "invalid_or_expired_state")
                        tenant, code_verifier = pending
                        if not self._zapier_client_id or not self._zapier_redirect_uri:
                            raise Denied(503, "zapier_not_configured")
                        from . import zapier_oauth
                        try:
                            tokens = await zapier_oauth.exchange_code(
                                self._zapier_client_id, self._zapier_redirect_uri, code, code_verifier)
                        except zapier_oauth.ZapierOAuthError:
                            raise Denied(502, "zapier_token_exchange_failed")
                        from kurt.core.mcp_client import MCPConnection, probe_connection
                        conn = MCPConnection(name="zapier", transport="http", url=zapier_oauth.MCP_URL,
                                             headers={"Authorization": f"Bearer {tokens['access_token']}"})
                        try:
                            probed = await probe_connection(conn)
                        except Exception:
                            raise Denied(502, "zapier_tool_probe_failed")
                        tool_dicts = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                                      for t in probed]
                        expires_at = time.time() + tokens.get("expires_in", 3600)
                        self.store.set_zapier_tokens(tenant, tokens["access_token"], tokens.get("refresh_token"),
                                                     expires_at, tool_dicts)
                        status, result = 200, {"status": "connected", "tool_count": len(tool_dicts)}
                else:
                    token = _extract_token(headers)
                    if not token:
                        raise Denied(401, "invalid_token")
                    # Authenticate before reading a potentially large body.
                    identity = self.store.identity(token)
                    if path == "/v1/me" and method == "GET":
                        status, result = 200, {"tenant":identity}
                    elif path == "/v1/conversation" and method == "GET":
                        status, result = 200, {"messages": self.store.conversation(identity["id"])}

                    elif path == "/v1/memory" and method == "GET":
                        status, result = 200, {"text": self.store.get_memory(identity["id"])}

                    elif path == "/v1/memory" and method == "POST":
                        data = memory_request(await self._read_json(receive, headers))
                        self.store.set_memory(identity["id"], data["text"])
                        status, result = 200, {"status": "saved"}

                    elif path == "/v1/composio/status" and method == "GET":
                        status, result = 200, {"connected": bool(self.store.get_composio_key(identity["id"]))}

                    elif path == "/v1/composio/key" and method == "POST":
                        data = composio_key_request(await self._read_json(receive, headers))
                        from kurt.core.mcp_client import MCPConnection, probe_connection, COMPOSIO_MCP_URL
                        conn = MCPConnection(name="composio", transport="http", url=COMPOSIO_MCP_URL,
                                             headers={"x-consumer-api-key": data["key"]})
                        try:
                            tools = await probe_connection(conn)
                        except Exception:
                            raise Denied(400, "invalid_composio_key")
                        tool_dicts = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                                      for t in tools]
                        self.store.set_composio_key(identity["id"], data["key"], tool_dicts)
                        status, result = 200, {"status": "connected", "tool_count": len(tool_dicts)}

                    elif path == "/v1/composio/key" and method == "DELETE":
                        self.store.clear_composio_key(identity["id"])
                        status, result = 200, {"status": "disconnected"}

                    elif path == "/v1/zapier/status" and method == "GET":
                        zapier = self.store.get_zapier_tokens(identity["id"])
                        status, result = 200, {"connected": bool(zapier),
                                               "tools": [{"name": t["name"], "description": t["description"]}
                                                         for t in zapier["tools"]] if zapier else []}

                    elif path == "/v1/zapier/connect" and method == "POST":
                        if not self._zapier_client_id or not self._zapier_redirect_uri:
                            raise Denied(503, "zapier_not_configured")
                        from . import zapier_oauth
                        state = secrets.token_urlsafe(24)
                        verifier, challenge = zapier_oauth.generate_pkce_pair()
                        self.store.create_oauth_pending(identity["id"], state, verifier)
                        authorize_url = zapier_oauth.build_authorize_url(
                            self._zapier_client_id, self._zapier_redirect_uri, state, challenge)
                        status, result = 200, {"authorize_url": authorize_url}

                    elif path == "/v1/zapier/key" and method == "DELETE":
                        self.store.clear_zapier(identity["id"])
                        status, result = 200, {"status": "disconnected"}

                    elif path == "/v1/n8n/status" and method == "GET":
                        status, result = 200, {"connected": bool(self.store.get_n8n_connection(identity["id"]))}

                    elif path == "/v1/n8n/connect" and method == "POST":
                        data = n8n_connect_request(await self._read_json(receive, headers))
                        from kurt.core.web_browse import validate_public_url
                        try:
                            validate_public_url(data["url"])
                        except ValueError:
                            raise Denied(400, "n8n_url_rejected")
                        from kurt.core.mcp_client import MCPConnection, probe_connection
                        headers_out = {"Authorization": f"Bearer {data['token']}"} if data["token"] else {}
                        conn = MCPConnection(name="n8n", transport="http", url=data["url"], headers=headers_out)
                        try:
                            tools = await probe_connection(conn)
                        except Exception:
                            raise Denied(400, "invalid_n8n_connection")
                        tool_dicts = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                                      for t in tools]
                        self.store.set_n8n_connection(identity["id"], data["url"], data["token"], tool_dicts)
                        status, result = 200, {"status": "connected", "tool_count": len(tool_dicts)}

                    elif path == "/v1/n8n/key" and method == "DELETE":
                        self.store.clear_n8n(identity["id"])
                        status, result = 200, {"status": "disconnected"}

                    elif path == "/v1/composio/toolkits" and method == "POST":
                        data = composio_toolkit_search_request(await self._read_json(receive, headers))
                        from kurt.hub.composio import toolkit_catalog
                        needle = data["query"].strip().casefold()
                        matched = [t for t in toolkit_catalog()
                                   if not needle or needle in (t["slug"] + " " + t["name"]).casefold()]
                        offset = data["offset"]
                        status, result = 200, {"total": len(matched), "offset": offset,
                                               "items": matched[offset:offset + data["limit"]]}

                    elif path == "/v1/composio/connect" and method == "POST":
                        data = composio_connect_request(await self._read_json(receive, headers))
                        composio_key = self.store.get_composio_key(identity["id"])
                        if not composio_key:
                            raise Denied(400, "composio_not_connected")
                        from kurt.hub.composio import toolkit_catalog
                        if data["toolkit"] not in {t["slug"] for t in toolkit_catalog()}:
                            raise Denied(400, "unknown_toolkit")
                        from kurt.core.mcp_client import MCPConnection, call_tool, COMPOSIO_MCP_URL
                        conn = MCPConnection(name="composio", transport="http", url=COMPOSIO_MCP_URL,
                                             headers={"x-consumer-api-key": composio_key})
                        raw = await call_tool(conn, "COMPOSIO_MANAGE_CONNECTIONS",
                                              {"toolkits": [{"name": data["toolkit"], "action": "add"}]})
                        try:
                            parsed = json.loads(raw)
                            redirect_url = parsed["data"]["results"][data["toolkit"]]["redirect_url"]
                        except (ValueError, KeyError, TypeError):
                            raise Denied(502, "composio_connect_failed")
                        status, result = 200, {"redirect_url": redirect_url}

                    elif path == "/v1/connectors" and method == "POST":
                        data = connector_request(await self._read_json(receive, headers))
                        from kurt.skills.manager import all_connectors
                        needle = data["query"].strip().casefold()
                        matched = [c for c in all_connectors()
                                   if not needle or needle in (c["name"] + " " + c["category"]).casefold()]
                        offset = data["offset"]
                        status, result = 200, {"total": len(matched), "offset": offset,
                                               "items": matched[offset:offset + data["limit"]]}

                    elif path == "/v1/catalog" and method == "POST":
                        data = catalog_request(await self._read_json(receive, headers))
                        from kurt.capabilities import runtime
                        status, result = 200, {"items": runtime.search(
                            data["query"], data["kind"], data["limit"], include_disabled=False)}

                    elif path == "/v1/skills" and method == "GET":
                        from kurt.skills.manager import all_skills
                        status, result = 200, {"skills": [
                            {"id": skill_id, "name": skill["name"], "description": skill["description"]}
                            for skill_id, skill in all_skills().items()
                        ]}

                    elif path == "/v1/threads" and method == "GET":
                        status, result = 200, {"threads": self.store.list_threads(identity["id"])}

                    elif path == "/v1/threads" and method == "POST":
                        data = thread_title_request(await self._read_json(receive, headers))
                        status, result = 200, {"id": self.store.create_thread(identity["id"], data["title"])}

                    elif (path.startswith("/v1/threads/") and path.endswith("/rename")
                          and method == "POST" and "/" not in path[len("/v1/threads/"):-len("/rename")]):
                        thread_id = path[len("/v1/threads/"):-len("/rename")]
                        data = thread_title_request(await self._read_json(receive, headers))
                        if not data["title"]:
                            raise ValueError("A thread title is required")
                        self.store.rename_thread(identity["id"], thread_id, data["title"])
                        status, result = 200, {"status": "renamed"}

                    elif (path.startswith("/v1/threads/") and method == "DELETE"
                          and "/" not in path[len("/v1/threads/"):]):
                        thread_id = path[len("/v1/threads/"):]
                        self.store.delete_thread(identity["id"], thread_id)
                        status, result = 200, {"status": "deleted"}

                    elif (path.startswith("/v1/threads/") and method == "GET"
                          and "/" not in path[len("/v1/threads/"):]):
                        thread_id = path[len("/v1/threads/"):]
                        self.store.check_thread_access(identity["id"], thread_id)
                        status, result = 200, {"messages": self.store.conversation(thread_id)}

                    elif (path in ("/v1/chat", "/v1/conversation", "/v1/native/run") or
                          (path.startswith("/v1/threads/") and method == "POST"
                           and "/" not in path[len("/v1/threads/"):])) and method == "POST":
                        thread_id = (identity["id"] if path == "/v1/conversation"
                                     else path[len("/v1/threads/"):] if path.startswith("/v1/threads/") else None)
                        if thread_id is not None and path != "/v1/conversation":
                            self.store.check_thread_access(identity["id"], thread_id)
                        data = await self._read_json(receive, headers)
                        shared = thread_id is not None
                        media_kind = None
                        skill_id = None
                        if shared:
                            if not {"prompt"} <= set(data) <= {"prompt", "kind", "skill_id"} or not isinstance(data["prompt"], str) or not data["prompt"].strip():
                                raise ValueError("Expected a text prompt")
                            prompt = data["prompt"].strip()
                            media_kind = data.get("kind")
                            if "kind" not in data:
                                command, _, remainder = prompt.partition(" ")
                                if command in ("/image", "/video"):
                                    media_kind, prompt = command[1:], remainder.strip()
                            if media_kind is not None and (media_kind not in ("image", "video") or not prompt):
                                raise ValueError("Expected image or video with a text prompt")
                            skill_id = data.get("skill_id")
                            if skill_id is not None:
                                from kurt.skills.manager import all_skills
                                if not isinstance(skill_id, str) or skill_id not in all_skills():
                                    raise ValueError("Invalid skill_id")
                            data = {"messages": [{"role": "user", "content": prompt}]}
                        action = "native" if path == "/v1/native/run" else "chat"
                        data = chat_request(data) if action == "chat" else native_request(data)
                        if ((media_kind and self.media is None) or
                                (action == "chat" and not media_kind and self.gateway is None) or
                                (action == "native" and self.runner is None)):
                            raise Denied(503, "capability_unavailable")
                        tenant, lease = self.store.reserve(token, action, shared=shared)
                        async def execute():
                            outcome = "failed"
                            conversation = None
                            try:
                                if action == "chat":
                                    messages = data["messages"]
                                    if shared:
                                        messages = recent_chat(self.store.conversation(thread_id) + messages)
                                    messages = scrub(messages, (token,))
                                    if media_kind:
                                        response = await self.media.generate(media_kind, messages[-1]["content"])
                                    else:
                                        # A picked skill_id is a per-turn override, not part of
                                        # the persisted transcript -- it never enters `messages`/
                                        # `conversation` below, only this one gateway call.
                                        gateway_messages = [{"role": item["role"], "content": item["content"]} for item in messages]
                                        if skill_id:
                                            from kurt.skills.manager import all_skills
                                            gateway_messages = [
                                                {"role": "system", "content": all_skills()[skill_id]["system_prompt"]},
                                                *gateway_messages,
                                            ]
                                        account_memory = self.store.get_memory(tenant)
                                        if account_memory:
                                            gateway_messages = [
                                                {"role": "system", "content": "Facts the user asked Kurt to remember about them:\n" + account_memory},
                                                *gateway_messages,
                                            ]
                                        mcp_connections = await self._mcp_connections_for(tenant)
                                        gateway_kwargs = {"mcp_connections": mcp_connections} if mcp_connections else {}
                                        response = await self.gateway.chat(gateway_messages, **gateway_kwargs)
                                    if shared:
                                        reply = response["content"]
                                        if not isinstance(reply, str) or not reply.strip():
                                            raise ProviderUnavailable("Hosted conversation reply is unavailable")
                                        answer = {"role": "assistant", "content": scrub(reply, (token,))}
                                        if media_kind:
                                            answer["media"] = scrub(response["media"], (token,))
                                        conversation = recent_chat(messages + [answer])
                                else:
                                    response = await asyncio.to_thread(self.runner.run, data)
                                outcome = "completed"
                                result = {"request_id":lease, "result":scrub(response, (token,))}
                                if conversation is not None:
                                    result["messages"] = conversation
                                return result
                            finally:
                                self.store.finish(tenant, lease, outcome, conversation=conversation,
                                                   thread_id=thread_id if shared else None)
                        # A disconnected client cannot release its lease while the
                        # underlying native thread/container is still running.
                        task = asyncio.create_task(execute())
                        self._jobs.add(task)
                        task.add_done_callback(self._jobs.discard)
                        def consume_exception(done):
                            if not done.cancelled():
                                done.exception()
                        task.add_done_callback(consume_exception)
                        result = await asyncio.shield(task)
                        status = 200

                    elif path.startswith("/v1/iap/") and method == "POST":
                        provider = path[len("/v1/iap/"):]
                        if provider not in ("apple", "google", "huawei"):
                            raise Denied(404, "not_found")
                        config = self.iap_config.get(provider)
                        if config is None:
                            raise Denied(503, "capability_unavailable")
                        data = await self._read_json(receive, headers)
                        product_id = await _verify_iap_purchase(provider, config, data)
                        plan, days = iap.plan_for_product(product_id)
                        self.store.grant(plan, days, tenant=identity["id"])
                        status, result = 200, {"tenant": self.store.identity(token)}

                    elif path == "/v1/mfa/status" and method == "GET":
                        account = self.store.account_by_tenant(identity["id"])
                        status, result = 200, {"enabled": bool(account and account["mfa_enabled"])}

                    elif path == "/v1/mfa/enroll" and method == "POST":
                        # No input fields -- ignore any body, same as /v1/logout.
                        secret = generate_secret()
                        self.store.begin_mfa_enrollment(identity["id"], secret)
                        account = self.store.account_by_tenant(identity["id"])
                        status, result = 200, {"secret": secret, "otpauth_uri": provisioning_uri(secret, account["email"])}

                    elif path == "/v1/mfa/confirm" and method == "POST":
                        data = mfa_code_request(await self._read_json(receive, headers))
                        pending_secret = self.store.mfa_pending_secret(identity["id"])
                        if not verify_totp(pending_secret, re.sub(r"\D", "", data["code"])):
                            raise Denied(400, "invalid_code")
                        backup_codes = [f"{secrets.randbelow(10**10):010d}" for _ in range(MFA_BACKUP_CODES)]
                        self.store.enable_mfa(identity["id"], [Store.digest(code) for code in backup_codes])
                        status, result = 200, {
                            "status": "enabled",
                            "backup_codes": [f"{code[:5]}-{code[5:]}" for code in backup_codes],
                        }

                    elif path == "/v1/mfa/disable" and method == "POST":
                        data = mfa_code_request(await self._read_json(receive, headers))
                        account = self.store.account_by_tenant(identity["id"])
                        if not (account and account["mfa_enabled"]):
                            raise Denied(400, "mfa_not_enabled")
                        if not _mfa_code_ok(self.store, identity["id"], account["mfa_secret"], data["code"]):
                            raise Denied(401, "invalid_code")
                        self.store.disable_mfa(identity["id"])
                        status, result = 200, {"status": "disabled"}

                    elif path == "/v1/devices" and method == "GET":
                        status, result = 200, {"devices": self.store.list_devices(identity["id"])}

                    elif path == "/v1/devices/pair-code" and method == "POST":
                        status, result = 200, {"code": self.store.create_pairing_code(identity["id"])}

                    elif path == "/v1/devices/poll" and method == "GET":
                        device = self.store.device_identity(token)
                        claimed = self.store.claim_pending_action(device["device_id"])
                        deadline = time.monotonic() + DEVICE_POLL_SECONDS
                        while claimed is None and time.monotonic() < deadline:
                            await asyncio.sleep(1)
                            claimed = self.store.claim_pending_action(device["device_id"])
                        status, result = 200, {"action": claimed}

                    elif path.startswith("/v1/devices/actions/") and path.endswith("/result") and method == "POST":
                        device = self.store.device_identity(token)
                        action_id = path[len("/v1/devices/actions/"):-len("/result")]
                        data = await self._read_json(receive, headers)
                        if set(data) != {"status", "result"} or data["status"] not in ("done", "error"):
                            raise Denied(400, "invalid_action_result")
                        self.store.record_action_result(device["device_id"], action_id, data["status"],
                                                         scrub(data["result"], (token,)))
                        status, result = 200, {"status": "recorded"}

                    elif path.startswith("/v1/devices/actions/") and method == "GET":
                        action_id = path[len("/v1/devices/actions/"):]
                        status, result = 200, {"action": self.store.get_action(identity["id"], action_id)}

                    elif path.startswith("/v1/devices/") and path.endswith("/actions") and method == "POST":
                        device_id = path[len("/v1/devices/"):-len("/actions")]
                        data = device_action_request(await self._read_json(receive, headers))
                        action_id = self.store.enqueue_action(identity["id"], device_id, data["task"])
                        status, result = 200, {"action_id": action_id}

                    elif path.startswith("/v1/devices/") and method == "DELETE" and "/" not in path[len("/v1/devices/"):]:
                        device_id = path[len("/v1/devices/"):]
                        self.store.revoke_device(identity["id"], device_id)
                        status, result = 200, {"status": "revoked"}

                    else:
                        raise Denied(404, "not_found")
        except Denied as exc:
            status, result = exc.status, {"error":exc.code}
        except IAP_ERRORS as exc:
            status, result = 402, {"error": "purchase_not_verified", "detail": str(exc)}
        except (ValueError, UnicodeError, RecursionError, TypeError):
            status, result = 400, {"error":"invalid_request"}
        except asyncio.TimeoutError:
            status, result = 408, {"error":"request_timeout"}
        except (WorkerUnavailable, ProviderUnavailable):
            status, result = 503, {"error":"execution_unavailable"}
        except Exception:
            # Never include exception messages, payloads or provider headers.
            status, result = 500, {"error":"internal_error"}
        if status == 204:
            encoded = b""
        else:
            encoded = json.dumps(result, allow_nan=False).encode()
            if len(encoded) > MAX_OUTPUT:
                status, encoded = 502, b'{"error":"response_too_large"}'
        response_headers = [
            (b"content-type",b"application/json"), (b"cache-control",b"no-store"),
            (b"x-content-type-options",b"nosniff"), (b"x-request-id",request_id.encode()),
            (b"content-length",str(len(encoded)).encode())]
        response_headers.extend(cors_headers)
        if set_cookie is not None:
            response_headers.append((b"set-cookie", set_cookie))
        await send({"type":"http.response.start", "status":status, "headers":response_headers})
        await send({"type":"http.response.body", "body":encoded})


def _client_ip(scope):
    client = scope.get("client")
    return client[0] if client else "unknown"


def _extract_token(headers):
    """Bearer header (CLI/mobile/desktop) or the kurt_session cookie (web) —
    one identity path either way, resolved the same way by Store.identity()."""
    auth = headers.get(b"authorization", b"").decode("ascii")
    if auth.startswith("Bearer "):
        return auth[7:]
    cookie_header = headers.get(b"cookie", b"").decode("ascii")
    for part in cookie_header.split(";"):
        name, _, value = part.strip().partition("=")
        if name == SESSION_COOKIE and value:
            return value
    return ""


def _session_cookie(token, days):
    max_age = days * 86400 if token else 0
    return f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age={max_age}".encode()


def _issue_session(store, token, client_mode):
    """cookie (default, web app): SameSite=Strict HttpOnly cookie, token never
    in the JSON body — the whole point of HttpOnly. bearer (extension/mobile):
    no cookie at all (SameSite=Strict cookies are never sent cross-site, which
    a chrome-extension:// origin always is) — the raw token goes in the body
    instead, for the caller to hold in its own storage (chrome.storage.local,
    OS keychain, ...) and send back as `Authorization: Bearer <token>`, same
    as the existing CLI/admin.py-issued tokens."""
    identity = store.identity(token)
    if client_mode == "bearer":
        return None, 200, {"tenant": identity, "token": token}
    return _session_cookie(token, SESSION_DAYS), 200, {"tenant": identity}


async def _verify_iap_purchase(provider, config, data):
    """Dispatch to the right store's verifier and return the verified
    product id. Raises one of IAP_ERRORS on any failure — the caller never
    grants a plan without a positively verified purchase."""
    if provider == "apple":
        if set(data) != {"signedTransaction"} or not isinstance(data["signedTransaction"], str):
            raise iap.IAPVerificationError("invalid_request")
        payload = iap_apple.verify_transaction(data["signedTransaction"], trusted_root_der=config["trusted_root_der"])
        return payload.get("productId")
    if provider == "google":
        if set(data) != {"productId", "purchaseToken"} or not all(isinstance(data[k], str) for k in data):
            raise iap.IAPVerificationError("invalid_request")
        item = await iap_google.verify_purchase(
            service_account=config["service_account"], package_name=config["package_name"],
            product_id=data["productId"], purchase_token=data["purchaseToken"],
        )
        return item.get("productId")
    if set(data) != {"productId", "purchaseToken"} or not all(isinstance(data[k], str) for k in data):
        raise iap.IAPVerificationError("invalid_request")
    purchase = await iap_huawei.verify_purchase(
        client_id=config["client_id"], client_secret=config["client_secret"],
        product_id=data["productId"], purchase_token=data["purchaseToken"],
    )
    return purchase.get("productId", data["productId"])


def create_app():
    """Uvicorn factory; reads server settings only, never ~/.kurt/.env.

    HTTPS is required by default — production puts this behind a TLS proxy
    (see deploy/saas/kurt-api.service's --proxy-headers). The only way off
    that default is the explicit KURT_SAAS_DEV_INSECURE_HTTP=1 opt-in below,
    for running a real local smoke test without a proxy in front. Never set
    it outside local development.
    """
    root = os.environ.get("KURT_SAAS_STATE_DIR")
    if not root or not Path(root).is_absolute():
        raise RuntimeError("Set an absolute KURT_SAAS_STATE_DIR for the server")
    gateway = None
    groq_key = os.environ.get("KURT_SAAS_GROQ_KEY")
    openrouter_key = os.environ.get("KURT_SAAS_OPENROUTER_KEY")
    groq_model = os.environ.get("KURT_SAAS_MODEL", "openai/gpt-oss-20b")
    if openrouter_key:
        gateway = HostedAutoGateway(groq_key, openrouter_key, groq_model)
    elif groq_key:
        gateway = GroqGateway(groq_key, groq_model)
    runner = None
    if os.environ.get("KURT_SAAS_WORKER_IMAGE"):
        runner = IsolatedRunner(os.environ["KURT_SAAS_WORKER_IMAGE"], os.environ.get("KURT_SAAS_DOCKER_SOCKET", "unix:///run/user/1000/docker.sock"))
    require_https = os.environ.get("KURT_SAAS_DEV_INSECURE_HTTP") != "1"
    if not require_https:
        import sys
        print("WARNING: KURT_SAAS_DEV_INSECURE_HTTP=1 — HTTPS enforcement is OFF. "
              "Local development only; never set this in production.", file=sys.stderr)
    # Explicit single web origin only — never a wildcard, since cookie-based
    # sessions require Access-Control-Allow-Credentials. Unset means no web
    # client (CLI/mobile/desktop Bearer-token usage is unaffected either way).
    allowed_origin = os.environ.get("KURT_SAAS_WEB_ORIGIN") or None
    if allowed_origin and allowed_origin.rstrip("/") != allowed_origin:
        raise RuntimeError("KURT_SAAS_WEB_ORIGIN must not have a trailing slash")
    iap_config = _load_iap_config()
    fal_key = os.environ.get("KURT_SAAS_FAL_KEY")
    media = HostedMedia(fal_key) if fal_key else None
    secret_key = os.environ.get("KURT_SAAS_SECRET_KEY")
    if not secret_key:
        import sys
        print("WARNING: KURT_SAAS_SECRET_KEY is unset -- a random key was generated for this "
              "process only. Any at-rest secret encrypted with it (e.g. a saved Composio key) "
              "becomes unreadable on the next restart. Set it explicitly in production.", file=sys.stderr)
    return App(Store(root, fernet_key=secret_key), gateway, runner, require_https=require_https,
               allowed_origin=allowed_origin, iap_config=iap_config, media=media,
               zapier_client_id=os.environ.get("KURT_SAAS_ZAPIER_CLIENT_ID"),
               zapier_redirect_uri=os.environ.get("KURT_SAAS_ZAPIER_REDIRECT_URI"))


def _load_iap_config():
    """Each provider is configured independently and is absent (not a
    broken/partial entry) unless all of its required settings are present —
    see kurt/saas/iap_apple.py / iap_google.py / iap_huawei.py for what each
    value is used for and where to obtain the real one. None of these are
    fabricated or bundled by this project."""
    config = {}
    apple_root_path = os.environ.get("KURT_SAAS_APPLE_ROOT_CA_PATH")
    if apple_root_path:
        config["apple"] = {"trusted_root_der": Path(apple_root_path).read_bytes()}
    google_sa_path = os.environ.get("KURT_SAAS_GOOGLE_SERVICE_ACCOUNT_PATH")
    google_package = os.environ.get("KURT_SAAS_GOOGLE_PACKAGE_NAME")
    if google_sa_path and google_package:
        config["google"] = {
            "service_account": json.loads(Path(google_sa_path).read_text()),
            "package_name": google_package,
        }
    huawei_client_id = os.environ.get("KURT_SAAS_HUAWEI_CLIENT_ID")
    huawei_client_secret = os.environ.get("KURT_SAAS_HUAWEI_CLIENT_SECRET")
    if huawei_client_id and huawei_client_secret:
        config["huawei"] = {"client_id": huawei_client_id, "client_secret": huawei_client_secret}
    return config
