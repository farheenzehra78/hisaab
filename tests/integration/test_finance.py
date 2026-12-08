import unittest
from datetime import date

from src.repositories.finance_repository import FinanceRepository
from src.services.finance import FinanceError, FinanceService, safe_per_day, status, to_paisa
from tests.integration import test_auth_flow as base

DAY = date(2026, 3, 10)  # a Tuesday; its week runs Mon 9 March to Sun 15 March


class FinanceTests(unittest.TestCase):
    """Integration tests against a real, isolated SQLite database.

    The database comes from AuthFlowTests.setUp. Calling it directly (instead of
    inheriting the class) stops pytest from re-running the auth tests here.
    """

    def setUp(self):
        base.AuthFlowTests.setUp(self)
        self.svc = FinanceService(FinanceRepository(self.db), self.auth)
        self.a, self.b = (self._token(n) for n in ("fin_a", "fin_b"))
        self.food = self.svc.save_category(self.a, "Food", "expense")

    def _token(self, name):
        self.auth.register(name, "password123")
        return self.auth.login(name, "password123")

    # ---------- amounts and budget boundaries ----------

    def test_amounts_and_boundaries(self):
        for bad in ["0", "-5", "abc", "1.001", "NaN"]:
            with self.assertRaises(FinanceError):
                to_paisa(bad)
        self.assertEqual([status(s, 100)[1] for s in (79, 80, 100, 101)],
                         ["OK", "Caution", "Over budget", "Over budget"])
        self.assertEqual(status(5, 0), (0.0, "OK"))

    def test_safe_per_day(self):
        self.assertEqual(safe_per_day(1000, 400, DAY, date(2026, 3, 15)), 100)
        self.assertEqual(safe_per_day(1000, 1200, DAY, DAY), 0)

    # ---------- create, persist, retrieve, summarize ----------

    def test_summary_budget_and_export(self):
        self.assertEqual(self.svc.summary(self.a, DAY, DAY)["net"], 0)
        self.svc.save_budget(self.a, "monthly", DAY, "500", self.food)
        self.svc.save_transaction(self.a, self.food, "500", DAY, "=1+1")
        self.assertEqual(self.svc.summary(self.a, DAY, DAY)["expense"], 50000)
        self.assertEqual(self.svc.budgets(self.a)[0]["status"], "Over budget")
        self.assertIn("'=1+1", self.svc.export_csv(self.a, DAY, DAY))

    def test_data_is_persisted_in_the_database(self):
        self.svc.save_transaction(self.a, self.food, "12.34", DAY, "coffee")
        fresh = FinanceService(FinanceRepository(self.db), self.auth)  # new repository object
        rows = fresh.transactions(self.a, DAY, DAY)
        self.assertEqual([(r["amount_paisa"], r["description"]) for r in rows], [(1234, "coffee")])
        self.assertEqual(fresh.summary(self.a, DAY, DAY)["expense"], 1234)

    def test_weekly_budget_counts_only_its_own_week(self):
        self.svc.save_budget(self.a, "weekly", DAY, "100", self.food)
        self.svc.save_transaction(self.a, self.food, "60", date(2026, 3, 9))
        self.svc.save_transaction(self.a, self.food, "60", date(2026, 3, 16))  # next week
        budget = self.svc.budgets(self.a)[0]
        self.assertEqual((budget["spent"], budget["percent"], budget["status"]),
                         (6000, 60.0, "OK"))

    # ---------- users edit and delete their own data ----------

    def test_user_can_edit_and_delete_own_transaction(self):
        tx = self.svc.save_transaction(self.a, self.food, "10", DAY, "old")
        self.svc.save_transaction(self.a, self.food, "25.50", DAY, "new", row_id=tx)
        rows = self.svc.transactions(self.a, DAY, DAY)
        self.assertEqual([(r["amount_paisa"], r["description"]) for r in rows], [(2550, "new")])
        self.svc.delete(self.a, "transactions", tx)
        self.assertEqual(self.svc.transactions(self.a, DAY, DAY), [])
        self.assertEqual(self.svc.summary(self.a, DAY, DAY)["expense"], 0)

    def test_category_in_use_cannot_be_deleted(self):
        self.svc.save_transaction(self.a, self.food, "10", DAY)
        with self.assertRaises(FinanceError):
            self.svc.delete(self.a, "categories", self.food)
        self.assertEqual(len(self.svc.transactions(self.a, DAY, DAY)), 1)

    # ---------- User B cannot touch User A's data ----------

    def test_other_user_is_blocked(self):
        tx = self.svc.save_transaction(self.a, self.food, "10", DAY)
        self.assertEqual(self.svc.transactions(self.b, DAY, DAY), [])
        self.assertNotIn("10.00", self.svc.export_csv(self.b, DAY, DAY))
        with self.assertRaises(FinanceError):
            self.svc.delete(self.b, "transactions", tx)
        with self.assertRaises(FinanceError):
            self.svc.save_transaction(self.b, self.food, "10", DAY, row_id=tx)
        # the attempts above must leave User A's record untouched
        rows = self.svc.transactions(self.a, DAY, DAY)
        self.assertEqual([(r["id"], r["amount_paisa"]) for r in rows], [(tx, 1000)])

    def test_other_user_cannot_use_or_change_categories(self):
        with self.assertRaises(FinanceError):
            self.svc.save_budget(self.b, "monthly", DAY, "100", self.food)
        with self.assertRaises(FinanceError):
            self.svc.save_category(self.b, "Renamed", row_id=self.food)
        with self.assertRaises(FinanceError):
            self.svc.delete(self.b, "categories", self.food)
        self.assertEqual([c["name"] for c in self.svc.categories(self.a)], ["Food"])
        self.assertEqual(self.svc.categories(self.b), [])

    def test_other_users_spending_does_not_leak_into_my_budget_or_summary(self):
        self.svc.save_transaction(self.a, self.food, "80", DAY)
        self.svc.save_budget(self.b, "monthly", DAY, "100")  # covers all of B's categories
        budget = self.svc.budgets(self.b)[0]
        self.assertEqual((budget["spent"], budget["status"]), (0, "OK"))
        self.assertEqual(self.svc.summary(self.b, DAY, DAY)["expense"], 0)
