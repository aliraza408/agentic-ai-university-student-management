"""Password hashing (scrypt) and JWT access tokens."""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings

N, R, P = 2**14, 8, 1


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    encoded = (base64.b64encode(part).decode() for part in (salt, _derive(password, salt, N, R, P)))
    return "$".join(("scrypt", str(N), str(R), str(P), *encoded))


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
        return hmac.compare_digest(actual, base64.b64decode(digest))
    except ValueError:
        return False


def _signing_key() -> str:
    key = get_settings().jwt_secret_key
    if len(key) < 32 or key == "change_me":
        raise RuntimeError("Set JWT_SECRET_KEY in .env to a random value of 32+ characters.")
    return key


def create_access_token(user_id: int, lifetime: timedelta | None = None) -> str:
    """The token carries only the user ID; role and scope are read from the database."""
    now = datetime.now(timezone.utc)
    lifetime = lifetime or timedelta(minutes=get_settings().access_token_expire_minutes)
    claims = {"sub": str(user_id), "iat": now, "exp": now + lifetime}
    return jwt.encode(claims, _signing_key(), algorithm=get_settings().jwt_algorithm)


def decode_access_token(token: str) -> int | None:
    """User ID from a valid, unexpired token, otherwise None."""
    try:
        claims = jwt.decode(token, _signing_key(), algorithms=[get_settings().jwt_algorithm],
                            options={"require": ["sub", "exp"]})
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
