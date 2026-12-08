"""Business rules for accounts."""
import re
import sqlite3

import jwt

from src.auth import security


class AuthError(Exception):
    pass


class AuthService:
    def __init__(self, users, secret):
        if not secret or len(secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        self.users, self.secret = users, secret

    def register(self, username, password):
        username = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{3,30}", username):
            raise AuthError("Username: 3-30 letters, numbers or underscores.")
        if not 8 <= len(password) <= 128:
            raise AuthError("Password must be 8-128 characters.")
        try:
            return self.users.add(username, security.hash_password(password))
        except sqlite3.IntegrityError:
            raise AuthError("That username is already taken.")

    def login(self, username, password):
        row = self.users.find_by_username(username.strip().lower())
        if not row or not security.verify_password(password, row[1]):
            raise AuthError("Wrong username or password.")
        return security.create_token(row[0], self.secret)

    def require_user(self, token):
        try:
            return security.read_token(token or "", self.secret)
        except jwt.InvalidTokenError:
            raise AuthError("Please log in again.")
