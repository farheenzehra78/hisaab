import os
import unittest

import jwt

from src.auth import security

SECRET = os.getenv("JWT_SECRET", "test-only-secret-" * 3)


class SecurityTests(unittest.TestCase):
    def test_password_hashing(self):
        stored = security.hash_password("password123")
        self.assertNotIn("password123", stored)
        self.assertTrue(security.verify_password("password123", stored))
        self.assertFalse(security.verify_password("wrong-password", stored))

    def test_valid_token(self):
        self.assertEqual(security.read_token(security.create_token(7, SECRET), SECRET), 7)

    def test_bad_tokens_rejected(self):
        bad = ["", "not-a-token",
               security.create_token(7, SECRET, minutes=-1),
               security.create_token(7, "another-secret-" * 3),
               jwt.encode({"sub": "7"}, SECRET, algorithm="HS256")]
        for token in bad:
            with self.subTest(token=token), self.assertRaises(jwt.InvalidTokenError):
                security.read_token(token, SECRET)
