"""Zapier's hosted MCP gateway (https://mcp.zapier.com/api/v1/connect) is a
full OAuth 2.0 + PKCE resource server (RFC 9728 protected-resource metadata
at that URL confirms it), unlike Composio's static bring-your-own-key
header. Kurt Web is registered with Zapier as a public OAuth client via
dynamic client registration (RFC 7591) -- the resulting client_id is server
config (KURT_SAAS_ZAPIER_CLIENT_ID), not a per-tenant secret.
"""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx

AUTHORIZE_URL = "https://mcp.zapier.com/oauth/authorize"
TOKEN_URL = "https://mcp.zapier.com/api/v1/oauth/token"
MCP_URL = "https://mcp.zapier.com/api/v1/connect"
SCOPE = "openid profile email"


def generate_pkce_pair():
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def build_authorize_url(client_id, redirect_uri, state, code_challenge):
    params = {
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "state": state, "code_challenge": code_challenge, "code_challenge_method": "S256",
        "scope": SCOPE,
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


class ZapierOAuthError(RuntimeError):
    pass


async def exchange_code(client_id, redirect_uri, code, code_verifier):
    data = {
        "grant_type": "authorization_code", "client_id": client_id, "redirect_uri": redirect_uri,
        "code": code, "code_verifier": code_verifier,
    }
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(TOKEN_URL, data=data)
    if response.status_code != 200:
        raise ZapierOAuthError(f"Token exchange failed (HTTP {response.status_code})")
    payload = response.json()
    if "access_token" not in payload:
        raise ZapierOAuthError("Token exchange response missing access_token")
    return payload


async def refresh_access_token(client_id, refresh_token):
    data = {"grant_type": "refresh_token", "client_id": client_id, "refresh_token": refresh_token}
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(TOKEN_URL, data=data)
    if response.status_code != 200:
        raise ZapierOAuthError(f"Token refresh failed (HTTP {response.status_code})")
    payload = response.json()
    if "access_token" not in payload:
        raise ZapierOAuthError("Token refresh response missing access_token")
    return payload
