from datetime import date

from src.repositories.finance_repository import FinanceRepository
from src.services.finance import FinanceError, FinanceService, status, to_paisa
from tests.integration import test_auth_flow as base

DAY = date(2026, 3, 10)


class FinanceTests(base.AuthFlowTests):
    def setUp(self):
        super().setUp()
        self.svc = FinanceService(FinanceRepository(self.db), self.auth)
        self.a, self.b = (self._token(n) for n in ("fin_a", "fin_b"))
        self.food = self.svc.save_category(self.a, "Food", "expense")

    def _token(self, name):
        self.auth.register(name, "password123")
        return self.auth.login(name, "password123")

    def test_amounts_and_boundaries(self):
        for bad in ["0", "-5", "abc", "1.001", "NaN"]:
            with self.assertRaises(FinanceError):
                to_paisa(bad)
        self.assertEqual([status(s, 100)[1] for s in (79, 80, 100, 101)],
                         ["OK", "Caution", "Over budget", "Over budget"])
        self.assertEqual(status(5, 0), (0.0, "OK"))

    def test_summary_budget_and_export(self):
        self.assertEqual(self.svc.summary(self.a, DAY, DAY)["net"], 0)
        self.svc.save_budget(self.a, "monthly", DAY, "500", self.food)
        self.svc.save_transaction(self.a, self.food, "500", DAY, "=1+1")
        self.assertEqual(self.svc.summary(self.a, DAY, DAY)["expense"], 50000)
        self.assertEqual(self.svc.budgets(self.a)[0]["status"], "Over budget")
        self.assertIn("'=1+1", self.svc.export_csv(self.a, DAY, DAY))

    def test_other_user_is_blocked(self):
        tx = self.svc.save_transaction(self.a, self.food, "10", DAY)
        self.assertEqual(self.svc.transactions(self.b, DAY, DAY), [])
        self.assertNotIn("10.00", self.svc.export_csv(self.b, DAY, DAY))
        with self.assertRaises(FinanceError):
            self.svc.delete(self.b, "transactions", tx)
        with self.assertRaises(FinanceError):
            self.svc.save_transaction(self.b, self.food, "10", DAY, row_id=tx)
    def test_safe_per_day(self):
        from src.services.finance import safe_per_day
        self.assertEqual(safe_per_day(1000, 400, DAY, date(2026, 3, 15)), 100)
        self.assertEqual(safe_per_day(1000, 1200, DAY, DAY), 0)