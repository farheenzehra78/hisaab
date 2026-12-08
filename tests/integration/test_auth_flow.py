import os
import sqlite3
import tempfile
import unittest

from src.auth.service import AuthError, AuthService
from src.db.database import connect, init_db
from src.repositories.user_repository import UserRepository

SECRET = os.getenv("JWT_SECRET", "test-only-secret-" * 3)


class AuthFlowTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()  # isolated test database
        self.addCleanup(folder.cleanup)
        self.db = os.path.join(folder.name, "test.db")
        init_db(self.db)
        self.auth = AuthService(UserRepository(self.db), SECRET)

    def test_register_login_access(self):
        user_id = self.auth.register("Ali_01", "password123")
        token = self.auth.login("ali_01", "password123")
        self.assertEqual(self.auth.require_user(token), user_id)

    def test_duplicate_and_wrong_password(self):
        self.auth.register("ali", "password123")
        with self.assertRaises(AuthError):
            self.auth.register("ALI", "password123")
        with self.assertRaises(AuthError):
            self.auth.login("ali", "wrong-password")

    def test_cannot_use_another_users_category(self):
        a = self.auth.register("usera", "password123")
        b = self.auth.register("userb", "password123")
        with self.assertRaises(sqlite3.IntegrityError):
            with connect(self.db) as conn:
                cat = conn.execute("INSERT INTO categories(user_id,name,type) "
                                   "VALUES (?,'Food','expense')", (a,)).lastrowid
                conn.execute("INSERT INTO transactions(user_id,category_id,type,amount_paisa,date) "
                             "VALUES (?,?,'expense',100,'2026-01-01')", (b, cat))
