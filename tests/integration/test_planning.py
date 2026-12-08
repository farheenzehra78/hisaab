from datetime import date

from src.services.finance import FinanceError
from src.services.planning import PlanningService, occurrences
from tests.integration import test_requirements as base

DAY = date(2026, 3, 1)


class PlanningTests(base.unittest.TestCase):
    setUp = base.RequirementTests.setUp
    token = base.RequirementTests.token

    def test_month_end_rule(self):
        self.assertEqual(occurrences(date(2026, 1, 31), "monthly", date(2026, 3, 31)),
                         [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)])
        self.assertEqual(len(occurrences(DAY, "weekly", date(2026, 3, 15))), 3)

    def test_recurring_and_target_are_private(self):
        plan = PlanningService(self.svc)
        rule = plan.add_recurring(self.a, self.food, "100", "monthly", DAY)
        plan.set_target(self.a, DAY, "500")
        self.assertEqual(plan.upcoming(self.b, DAY), [])
        self.assertIsNone(plan.target_progress(self.b, DAY))
        with self.assertRaises(FinanceError):
            plan.delete_recurring(self.b, rule)
        with self.assertRaises(FinanceError):
            plan.add_recurring(self.b, self.food, "1", "monthly", DAY)
        plan.set_target(self.a, DAY, "800")
        self.assertEqual(plan.target_progress(self.a, DAY), (0, 80000))