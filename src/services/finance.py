"""Business rules. Every method takes the JWT and reads the user ID from it."""
import csv
import io
import sqlite3
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation


class FinanceError(Exception):
    pass


def to_paisa(text):
    try:
        value = Decimal(str(text).strip())
        if not value.is_finite() or not 0 < value <= 10**9 or value != round(value, 2):
            raise FinanceError("Amount must be above 0, with at most 2 decimals.")
    except InvalidOperation:
        raise FinanceError("Enter a valid amount.")
    return int(value * 100)


def period_range(period, day):
    if period == "weekly":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = day.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)


def status(spent, limit):
    percent = spent * 100 / limit if limit > 0 else 0.0
    label = "Over budget" if percent >= 100 else "Caution" if percent >= 80 else "OK"
    return round(percent, 1), label


class FinanceService:
    def __init__(self, repo, auth):
        self.repo, self.auth = repo, auth

    def _save(self, token, table, data, row_id=None):
        user = self.auth.require_user(token)
        try:
            if row_id is None:
                return self.repo.insert(table, user, data)
            if not self.repo.update(table, user, row_id, data):
                raise FinanceError("Record not found.")
            return row_id
        except sqlite3.IntegrityError:
            raise FinanceError("Duplicate name or invalid category.")

    def delete(self, token, table, row_id):
        user = self.auth.require_user(token)
        try:
            if not self.repo.delete(table, user, row_id):
                raise FinanceError("Record not found.")
        except sqlite3.IntegrityError:
            raise FinanceError("This category is in use, so it cannot be deleted.")

    def categories(self, token):
        user = self.auth.require_user(token)
        return self.repo.query("SELECT id,name,type FROM categories WHERE user_id=? ORDER BY name", (user,))

    def save_category(self, token, name, kind=None, row_id=None):
        if not name.strip():
            raise FinanceError("Category name is required.")
        data = {"name": name.strip()}
        if row_id is None:  # type is fixed after creation
            data["type"] = kind
        return self._save(token, "categories", data, row_id)

    def save_transaction(self, token, category_id, amount, day, description="", row_id=None):
        category = next((c for c in self.categories(token) if c["id"] == category_id), None)
        if not category:
            raise FinanceError("Choose one of your own categories.")
        data = {"category_id": category_id, "type": category["type"], "amount_paisa": to_paisa(amount),
                "date": day.isoformat(), "description": description.strip()[:200]}
        return self._save(token, "transactions", data, row_id)

    def transactions(self, token, start, end):
        if start > end:
            raise FinanceError("Start date must not be after end date.")
        user = self.auth.require_user(token)
        return self.repo.query(
            "SELECT t.id,t.date,t.type,c.name AS category,t.category_id,t.amount_paisa,t.description "
            "FROM transactions t JOIN categories c ON c.id=t.category_id "
            "WHERE t.user_id=? AND t.date BETWEEN ? AND ? ORDER BY t.date DESC,t.id DESC",
            (user, start.isoformat(), end.isoformat()))

    def summary(self, token, start, end):
        income = expense = 0
        by_category, by_month = {}, {}
        for t in self.transactions(token, start, end):
            amount = t["amount_paisa"]
            month = by_month.setdefault(t["date"][:7], {"income": 0, "expense": 0})
            month[t["type"]] += amount
            if t["type"] == "income":
                income += amount
            else:
                expense += amount
                by_category[t["category"]] = by_category.get(t["category"], 0) + amount
        return {"income": income, "expense": expense, "net": income - expense,
                "by_category": by_category, "by_month": dict(sorted(by_month.items()))}

    def budgets(self, token):
        user = self.auth.require_user(token)
        rows = self.repo.query(
            "SELECT b.*,c.name AS category FROM budgets b LEFT JOIN categories c ON c.id=b.category_id "
            "WHERE b.user_id=? ORDER BY b.start_date DESC", (user,))
        for b in rows:
            start, end = period_range(b["period"], date.fromisoformat(b["start_date"]))
            spent = sum(t["amount_paisa"] for t in self.transactions(token, start, end)
                        if t["type"] == "expense" and b["category_id"] in (None, t["category_id"]))
            b["spent"] = spent
            b["percent"], b["status"] = status(spent, b["limit_paisa"])
        return rows

    def save_budget(self, token, period, day, amount, category_id=None, row_id=None):
        start = period_range(period, day)[0].isoformat()
        if category_id and not any(c["id"] == category_id and c["type"] == "expense"
                                   for c in self.categories(token)):
            raise FinanceError("Choose one of your expense categories.")
        if any(b["id"] != row_id and (b["period"], b["start_date"], b["category_id"]) ==
               (period, start, category_id) for b in self.budgets(token)):
            raise FinanceError("That budget already exists. Edit it instead.")
        data = {"period": period, "start_date": start, "category_id": category_id,
                "limit_paisa": to_paisa(amount)}
        return self._save(token, "budgets", data, row_id)

    def export_csv(self, token, start, end):
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["date", "type", "category", "amount", "description"])
        safe = lambda s: "'" + s if s.startswith(("=", "+", "-", "@", "\t", "\r")) else s
        for t in self.transactions(token, start, end):
            writer.writerow([t["date"], t["type"], safe(t["category"]),
                             f"{t['amount_paisa'] / 100:.2f}", safe(t["description"])])
        return out.getvalue()

def safe_per_day(limit, spent, today, end):
    """Paisa that can be spent each remaining day (today included)."""
    return max(limit - spent, 0) // max((end - today).days + 1, 1)

def weekly_totals(rows):
    """Income and expense per week (weeks start on Monday)."""
    weeks = {}
    for t in rows:
        start = period_range("weekly", date.fromisoformat(t["date"]))[0].isoformat()
        week = weeks.setdefault(start, {"income": 0, "expense": 0})
        week[t["type"]] += t["amount_paisa"]
    return dict(sorted(weeks.items()))