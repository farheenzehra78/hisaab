"""Recurring transactions and monthly savings targets."""
import calendar
from datetime import date, timedelta

from src.services.finance import FinanceError, period_range, to_paisa


def occurrences(first, frequency, until):
    """Due dates from first to until. Short months use their last day."""
    dates, step, day = [], 0, first
    while day <= until:
        dates.append(day)
        step += 1
        if frequency == "weekly":
            day = first + timedelta(weeks=step)
        else:
            year, month = divmod(first.year * 12 + first.month - 1 + step, 12)
            last = calendar.monthrange(year, month + 1)[1]
            day = date(year, month + 1, min(first.day, last))
    return dates


class PlanningService:
    def __init__(self, finance):
        self.finance, self.repo, self.auth = finance, finance.repo, finance.auth

    def add_recurring(self, token, category_id, amount, frequency, first):
        user = self.auth.require_user(token)
        if not any(c["id"] == category_id for c in self.finance.categories(token)):
            raise FinanceError("Choose one of your own categories.")
        if frequency not in ("weekly", "monthly"):
            raise FinanceError("Frequency must be weekly or monthly.")
        return self.repo.insert("recurring", user, {
            "category_id": category_id, "amount_paisa": to_paisa(amount),
            "frequency": frequency, "next_due": first.isoformat()})

    def recurring(self, token):
        user = self.auth.require_user(token)
        return self.repo.query(
            "SELECT r.*,c.name AS category FROM recurring r JOIN categories c "
            "ON c.id=r.category_id WHERE r.user_id=?", (user,))

    def upcoming(self, token, today, days=60):
        until = today + timedelta(days=days)
        return sorted(
            ({"date": d, "category": r["category"], "amount_paisa": r["amount_paisa"]}
             for r in self.recurring(token)
             for d in occurrences(date.fromisoformat(r["next_due"]), r["frequency"], until)
             if d >= today), key=lambda item: item["date"])

    def delete_recurring(self, token, row_id):
        self.finance.delete(token, "recurring", row_id)

    def set_target(self, token, day, amount):
        user = self.auth.require_user(token)
        data = {"month": day.strftime("%Y-%m"), "target_paisa": to_paisa(amount)}
        old = self.repo.query("SELECT id FROM savings_targets WHERE user_id=? AND month=?",
                              (user, data["month"]))
        if old:
            self.repo.update("savings_targets", user, old[0]["id"], data)
        else:
            self.repo.insert("savings_targets", user, data)

    def target_progress(self, token, day):
        user = self.auth.require_user(token)
        rows = self.repo.query(
            "SELECT target_paisa FROM savings_targets WHERE user_id=? AND month=?",
            (user, day.strftime("%Y-%m")))
        if not rows:
            return None
        saved = self.finance.summary(token, *period_range("monthly", day))["net"]
        return saved, rows[0]["target_paisa"]