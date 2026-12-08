"""Password hashing (scrypt) and JWT creation/validation."""
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt


def _scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password):
    salt = os.urandom(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def verify_password(password, stored):
    salt, digest = stored.split(":")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def create_token(user_id, secret, minutes=30):
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(claims, secret, algorithm="HS256")


def read_token(token, secret):
    """Return the user ID, or raise jwt.InvalidTokenError."""
    claims = jwt.decode(token, secret, algorithms=["HS256"],
                        options={"require": ["sub", "iat", "exp"]})
    return int(claims["sub"])
