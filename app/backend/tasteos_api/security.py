"""Password hashing and signed session tokens (standard library only).

* Passwords: PBKDF2-HMAC-SHA256, 200k iterations, 16-byte random salt.
* Tokens:    base64url("<user_id>.<expiry_unix>") + "." + HMAC-SHA256 signature,
             signed with SECRET_KEY. Stateless, so any API replica can verify them.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

_ITERATIONS = 200_000


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${_b64(salt)}${_b64(dk)}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algo, iters, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), _unb64(salt), int(iters))
        return hmac.compare_digest(dk, _unb64(digest))
    except (ValueError, TypeError):
        return False


def _sign(payload: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())


def make_token(user_id: int, secret: str, ttl_seconds: int) -> str:
    payload = f"{user_id}.{int(time.time()) + ttl_seconds}"
    return f"{_b64(payload.encode())}.{_sign(payload, secret)}"


def read_token(token: str, secret: str) -> int | None:
    """Return the user id if the token is authentic and not expired."""
    try:
        enc, sig = token.split(".")
        payload = _unb64(enc).decode()
        if not hmac.compare_digest(sig, _sign(payload, secret)):
            return None
        user_id, exp = payload.split(".")
        if int(exp) < time.time():
            return None
        return int(user_id)
    except (ValueError, UnicodeDecodeError):
        return None
