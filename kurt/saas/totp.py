"""Stdlib-only TOTP (RFC 6238) for account two-factor authentication.

HMAC-SHA1, 30-second step, 6 digits — the default every authenticator app
(Google Authenticator, Authy, 1Password, ...) accepts with no extra config.
Mirrors auth.py's "verify, never recover" posture: a secret is generated
once and handed to the caller, never reconstructed from storage.
"""
import base64
import binascii
import hmac
import re
import secrets
import struct
import time
from urllib.parse import quote

_STEP = 30
_DIGITS = 6


def generate_secret():
    """160 random bits, base32-encoded with no padding — the conventional
    secret size/format for authenticator apps."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _hotp(secret_b32, counter):
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    digest = hmac.new(key, struct.pack(">Q", counter), "sha1").digest()
    offset = digest[-1] & 0x0F
    code = (int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF) % 10 ** _DIGITS
    return f"{code:0{_DIGITS}d}"


def verify_totp(secret_b32, code, *, window=1, at=None):
    """Accept the current code or one step of clock drift either way."""
    if not isinstance(code, str) or not re.fullmatch(r"\d{6}", code):
        return False
    if not isinstance(secret_b32, str) or not secret_b32:
        return False
    counter = int((at if at is not None else time.time()) // _STEP)
    try:
        return any(hmac.compare_digest(_hotp(secret_b32, counter + offset), code)
                   for offset in range(-window, window + 1))
    except (ValueError, binascii.Error):
        return False


def provisioning_uri(secret_b32, email, issuer="Kurt"):
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"
