"""Unit tests for the finance business rules (FR-03, FR-06, FR-07, FR-08, FR-11).

These tests use small fake repository/auth objects, so they need no database,
no JWT_SECRET, and can never touch the demonstration data.
"""
import csv
import io
from datetime import date

import pytest

from src.services.finance import (
    FinanceError,
    FinanceService,
    period_range,
    safe_per_day,
    status,
    to_paisa,
    weekly_totals,
)


# ---------- fakes ----------

class FakeAuth:
    def require_user(self, token):
        return 1


class FakeRepo:
    def __init__(self, categories=(), transactions=(), budgets=()):
        self.categories = list(categories)
        self.transactions = list(transactions)
        self.budgets = list(budgets)
        self.inserted = []
        self.updated = []

    def query(self, sql, params=()):
        if "FROM budgets" in sql:
            return [dict(r) for r in self.budgets]
        if "FROM categories" in sql:
            return [dict(r) for r in self.categories]
        return [dict(r) for r in self.transactions]

    def insert(self, table, user, data):
        self.inserted.append((table, user, data))
        return len(self.inserted)

    def update(self, table, user, row_id, data):
        self.updated.append((table, user, row_id, data))
        return True


def make_service(**kwargs):
    repo = FakeRepo(**kwargs)
    return FinanceService(repo, FakeAuth()), repo


def tx(day, kind, category, amount, category_id=1, description=""):
    return {"date": day, "type": kind, "category": category, "category_id": category_id,
            "amount_paisa": amount, "description": description}


FOOD = {"id": 1, "name": "Food", "type": "expense"}
SALARY = {"id": 2, "name": "Salary", "type": "income"}
MONTHLY_ALL = {"id": 1, "period": "monthly", "start_date": "2026-12-01",
               "category_id": None, "limit_paisa": 10000, "category": None}


# ---------- amount validation ----------

@pytest.mark.parametrize("text,expected", [
    ("0.01", 1), ("19.99", 1999), ("100", 10000), (" 5.5 ", 550),
    (1250, 125000), ("1000000000", 10**11),
])
def test_to_paisa_accepts_valid_amounts(text, expected):
    assert to_paisa(text) == expected + 1  # DELIBERATE FAILURE for CI demo


@pytest.mark.parametrize("text", [
    "0", "0.00", "-1", "-0.01", "abc", "", None, "1.234", "10.005",
    "1000000000.01", "NaN", "Infinity",
])
def test_to_paisa_rejects_invalid_amounts(text):
    with pytest.raises(FinanceError):
        to_paisa(text)


# ---------- period ranges ----------

@pytest.mark.parametrize("day,expected", [
    (date(2026, 12, 8), (date(2026, 12, 1), date(2026, 12, 31))),
    (date(2026, 2, 15), (date(2026, 2, 1), date(2026, 2, 28))),
    (date(2028, 2, 10), (date(2028, 2, 1), date(2028, 2, 29))),  # leap year
    (date(2026, 1, 31), (date(2026, 1, 1), date(2026, 1, 31))),
])
def test_monthly_period_range(day, expected):
    assert period_range("monthly", day) == expected


@pytest.mark.parametrize("day", [date(2026, 12, d) for d in range(7, 14)])
def test_weekly_period_runs_monday_to_sunday(day):
    assert period_range("weekly", day) == (date(2026, 12, 7), date(2026, 12, 13))


def test_weekly_period_crosses_year_boundary():
    assert period_range("weekly", date(2027, 1, 1)) == (date(2026, 12, 28), date(2027, 1, 3))


# ---------- budget utilization boundaries ----------

@pytest.mark.parametrize("spent,limit,expected", [
    (0, 10000, (0.0, "OK")),
    (79, 100, (79.0, "OK")),               # just below the warning level
    (80, 100, (80.0, "Caution")),          # warning boundary
    (99, 100, (99.0, "Caution")),
    (100, 100, (100.0, "Over budget")),    # exactly at budget
    (150, 100, (150.0, "Over budget")),
    (0, 0, (0.0, "OK")),                   # zero budget, nothing spent
    (500, 0, (0.0, "OK")),                 # zero budget must not divide by zero
])
def test_status_boundaries(spent, limit, expected):
    assert status(spent, limit) == expected


def test_safe_per_day_normal_and_rounding_down():
    assert safe_per_day(30000, 0, date(2026, 12, 1), date(2026, 12, 30)) == 1000
    assert safe_per_day(1000, 0, date(2026, 12, 1), date(2026, 12, 3)) == 333


def test_safe_per_day_last_day_over_budget_and_past_end():
    assert safe_per_day(10000, 2500, date(2026, 12, 30), date(2026, 12, 30)) == 7500
    assert safe_per_day(10000, 10000, date(2026, 12, 1), date(2026, 12, 30)) == 0
    assert safe_per_day(10000, 15000, date(2026, 12, 1), date(2026, 12, 30)) == 0
    assert safe_per_day(10000, 0, date(2026, 12, 31), date(2026, 12, 30)) == 10000


# ---------- totals, aggregation, trends ----------

def test_summary_totals_categories_and_months():
    rows = [
        tx("2026-12-02", "expense", "Transport", 3000, 3),
        tx("2026-12-01", "expense", "Food", 20000),
        tx("2026-12-02", "expense", "Food", 5000),
        tx("2026-12-03", "income", "Salary", 5000, 2),
        tx("2026-11-30", "income", "Salary", 100000, 2),
    ]
    service, _ = make_service(transactions=rows)
    result = service.summary("valid", date(2026, 11, 1), date(2026, 12, 31))
    assert result["income"] == 105000
    assert result["expense"] == 28000
    assert result["net"] == 77000
    assert result["by_category"] == {"Food": 25000, "Transport": 3000}
    assert list(result["by_month"]) == ["2026-11", "2026-12"]
    assert result["by_month"]["2026-12"] == {"income": 5000, "expense": 28000}


def test_summary_empty_period():
    service, _ = make_service()
    result = service.summary("valid", date(2026, 12, 1), date(2026, 12, 31))
    assert result == {"income": 0, "expense": 0, "net": 0, "by_category": {}, "by_month": {}}


def test_summary_net_can_be_negative():
    service, _ = make_service(transactions=[tx("2026-12-01", "expense", "Food", 900),
                                            tx("2026-12-02", "income", "Salary", 400, 2)])
    assert service.summary("valid", date(2026, 12, 1), date(2026, 12, 31))["net"] == -500


def test_income_is_not_counted_in_category_spending():
    service, _ = make_service(transactions=[tx("2026-12-01", "income", "Salary", 5000, 2)])
    assert service.summary("valid", date(2026, 12, 1), date(2026, 12, 31))["by_category"] == {}


def test_start_date_after_end_date_is_rejected():
    service, _ = make_service()
    with pytest.raises(FinanceError):
        service.transactions("valid", date(2026, 12, 31), date(2026, 12, 1))


def test_weekly_totals_groups_by_monday_week():
    rows = [
        tx("2026-12-14", "expense", "Food", 700),
        tx("2026-12-13", "expense", "Food", 300),   # Sunday, still the 7 Dec week
        tx("2026-12-07", "income", "Salary", 5000, 2),
    ]
    assert weekly_totals(rows) == {
        "2026-12-07": {"income": 5000, "expense": 300},
        "2026-12-14": {"income": 0, "expense": 700},
    }
    assert weekly_totals([]) == {}


# ---------- budget monitoring through the service ----------

@pytest.mark.parametrize("spent,label,percent", [
    (0, "OK", 0.0),
    (7900, "OK", 79.0),
    (8000, "Caution", 80.0),
    (10000, "Over budget", 100.0),   # exactly at budget
    (12500, "Over budget", 125.0),
])
def test_budget_utilization_levels(spent, label, percent):
    rows = [tx("2026-12-05", "expense", "Food", spent)] if spent else []
    service, _ = make_service(budgets=[MONTHLY_ALL], transactions=rows)
    budget = service.budgets("valid")[0]
    assert (budget["spent"], budget["percent"], budget["status"]) == (spent, percent, label)


def test_category_budget_counts_only_its_own_expenses():
    budget = dict(MONTHLY_ALL, category_id=1, category="Food")
    rows = [
        tx("2026-12-05", "expense", "Food", 6000, 1),
        tx("2026-12-06", "expense", "Transport", 9000, 3),
        tx("2026-12-07", "income", "Salary", 50000, 1),
    ]
    service, _ = make_service(budgets=[budget], transactions=rows)
    result = service.budgets("valid")[0]
    assert (result["spent"], result["percent"], result["status"]) == (6000, 60.0, "OK")


def test_overall_budget_counts_all_expenses_but_not_income():
    rows = [
        tx("2026-12-05", "expense", "Food", 6000, 1),
        tx("2026-12-06", "expense", "Transport", 9000, 3),
        tx("2026-12-07", "income", "Salary", 50000, 2),
    ]
    service, _ = make_service(budgets=[MONTHLY_ALL], transactions=rows)
    result = service.budgets("valid")[0]
    assert (result["spent"], result["status"]) == (15000, "Over budget")


def test_zero_limit_budget_is_handled_safely():
    budget = dict(MONTHLY_ALL, limit_paisa=0)
    service, _ = make_service(budgets=[budget], transactions=[tx("2026-12-05", "expense", "Food", 5000)])
    result = service.budgets("valid")[0]
    assert (result["percent"], result["status"]) == (0.0, "OK")


# ---------- validation in save operations ----------

def test_save_transaction_uses_category_type_and_cleans_input():
    service, repo = make_service(categories=[FOOD])
    service.save_transaction("valid", 1, "19.99", date(2026, 12, 1), "  lunch  ")
    _, user, data = repo.inserted[0]
    assert user == 1
    assert data == {"category_id": 1, "type": "expense", "amount_paisa": 1999,
                    "date": "2026-12-01", "description": "lunch"}


def test_save_transaction_truncates_long_description():
    service, repo = make_service(categories=[FOOD])
    service.save_transaction("valid", 1, "5", date(2026, 12, 1), "x" * 300)
    assert len(repo.inserted[0][2]["description"]) == 200


@pytest.mark.parametrize("category_id,amount", [(99, "10"), (1, "0"), (1, "-5"), (1, "abc")])
def test_save_transaction_rejects_bad_category_or_amount(category_id, amount):
    service, repo = make_service(categories=[FOOD])
    with pytest.raises(FinanceError):
        service.save_transaction("valid", category_id, amount, date(2026, 12, 1))
    assert repo.inserted == []


@pytest.mark.parametrize("name", ["", "   "])
def test_save_category_requires_a_name(name):
    service, repo = make_service()
    with pytest.raises(FinanceError):
        service.save_category("valid", name, "expense")
    assert repo.inserted == []


def test_budget_category_must_be_an_expense_category():
    service, repo = make_service(categories=[FOOD, SALARY])
    with pytest.raises(FinanceError):
        service.save_budget("valid", "monthly", date(2026, 12, 8), "500", category_id=2)
    assert repo.inserted == []


def test_duplicate_budget_is_rejected_but_editing_it_is_allowed():
    service, repo = make_service(budgets=[MONTHLY_ALL])
    with pytest.raises(FinanceError):
        service.save_budget("valid", "monthly", date(2026, 12, 15), "600")
    service.save_budget("valid", "monthly", date(2026, 12, 15), "600", row_id=1)
    assert repo.updated[0][3]["limit_paisa"] == 60000
    assert repo.updated[0][3]["start_date"] == "2026-12-01"


# ---------- export ----------

def test_export_csv_formats_amounts_and_blocks_formula_injection():
    rows = [
        tx("2026-12-01", "expense", "=SUM(A1)", 1999, description="@evil"),
        tx("2026-12-02", "income", "Salary", 5000, description=""),
    ]
    service, _ = make_service(transactions=rows)
    lines = list(csv.reader(io.StringIO(service.export_csv("valid", date(2026, 12, 1), date(2026, 12, 31)))))
    assert lines[0] == ["date", "type", "category", "amount", "description"]
    assert lines[1] == ["2026-12-01", "expense", "'=SUM(A1)", "19.99", "'@evil"]
    assert lines[2] == ["2026-12-02", "income", "Salary", "50.00", ""]
