import os
import tempfile
import time
import unittest
from datetime import date

import jwt

from src.auth.service import AuthService
from src.db.database import init_db
from src.repositories.finance_repository import FinanceRepository
from src.repositories.user_repository import UserRepository
from src.services.finance import FinanceError, FinanceService, weekly_totals

SECRET = os.getenv("JWT_SECRET") or "test-only-secret-" * 3
MARCH = (date(2026, 3, 1), date(2026, 3, 31))


class RequirementTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = os.path.join(folder.name, "test.db")
        init_db(db)
        self.auth = AuthService(UserRepository(db), SECRET)
        self.svc = FinanceService(FinanceRepository(db), self.auth)
        self.a, self.b = self.token("usera"), self.token("userb")
        self.food = self.svc.save_category(self.a, "Food", "expense")
        self.pay = self.svc.save_category(self.a, "Salary", "income")

    def token(self, name):
        self.auth.register(name, "password123")
        return self.auth.login(name, "password123")

    def add(self, category, amount, day):
        return self.svc.save_transaction(self.a, category, amount, day)

    def test_jwt_claims(self):
        claims = jwt.decode(self.a, SECRET, algorithms=["HS256"])
        self.assertEqual(set(claims), {"sub", "iat", "exp"})
        self.assertEqual(claims["exp"] - claims["iat"], 1800)

    def test_services_reject_forged_expired_and_missing_tokens(self):
        uid = jwt.decode(self.a, SECRET, algorithms=["HS256"])["sub"]
        now = int(time.time())
        forged = jwt.encode({"sub": uid, "iat": now, "exp": now + 600}, "x" * 40, algorithm="HS256")
        expired = jwt.encode({"sub": uid, "iat": now - 3600, "exp": now - 1800}, SECRET, algorithm="HS256")
        for bad in (forged, expired, "", "not-a-token"):
            with self.assertRaises(Exception):
                self.svc.summary(bad, *MARCH)
            with self.assertRaises(Exception):
                self.svc.save_transaction(bad, self.food, "5", MARCH[0])
        self.assertEqual(self.svc.transactions(self.a, *MARCH), [])

    def test_totals_date_filter_and_categories(self):
        self.add(self.pay, "1000", date(2026, 3, 1))
        self.add(self.food, "100", date(2026, 3, 2))
        self.add(self.food, "50", date(2026, 3, 31))
        self.add(self.food, "999", date(2026, 4, 1))  # outside the range
        data = self.svc.summary(self.a, *MARCH)
        self.assertEqual((data["income"], data["expense"], data["net"]), (100000, 15000, 85000))
        self.assertEqual(data["by_category"], {"Food": 15000})
        weeks = weekly_totals(self.svc.transactions(self.a, *MARCH))
        self.assertEqual(sum(w["expense"] for w in weeks.values()), 15000)

    def test_budget_warnings_follow_stored_data(self):
        self.svc.save_budget(self.a, "monthly", MARCH[0], "100", self.food)
        tx = self.add(self.food, "50", MARCH[0])
        self.assertEqual(self.svc.budgets(self.a)[0]["status"], "OK")
        self.svc.save_transaction(self.a, self.food, "100", MARCH[0], row_id=tx)
        self.assertEqual(self.svc.budgets(self.a)[0]["percent"], 100.0)
        self.assertEqual(self.svc.budgets(self.a)[0]["status"], "Over budget")
        self.assertIn("100.00", self.svc.export_csv(self.a, *MARCH))

    def test_budget_privacy(self):
        budget = self.svc.save_budget(self.a, "monthly", MARCH[0], "100")
        self.assertEqual(self.svc.budgets(self.b), [])
        with self.assertRaises(FinanceError):
            self.svc.save_budget(self.b, "monthly", MARCH[0], "5", row_id=budget)
        with self.assertRaises(FinanceError):
            self.svc.delete(self.b, "budgets", budget)
        self.assertEqual(self.svc.budgets(self.a)[0]["limit_paisa"], 10000)