# Hisaab: personal finance manager

A local, multi-user personal finance app built with Streamlit and SQLite.
Users register, log in (JWT), record income and expenses, set budgets,
and review spending analytics. All data in this project is fictional.

## Features

- Registration, login and logout (hashed passwords, signed JWT with expiry)
- Income and expense transactions with categories (create, view, edit, delete)
- Weekly or monthly budgets, overall or per category, with warnings
- Totals, net balance, category spending, monthly and weekly trends
- Recurring transactions and savings targets
- CSV export of the logged-in user's own records
- Every query is filtered by the authenticated user (no cross-user access)

## Requirements

Python 3.12 or newer (CI runs 3.12).

## Setup

    python -m venv .venv
    # Windows PowerShell:  .venv\Scripts\Activate.ps1
    # macOS/Linux:         source .venv/bin/activate
    pip install -r requirements.txt

Set a secret of 32+ random characters (never commit it):

    # PowerShell
    $env:JWT_SECRET = python -c "import secrets; print(secrets.token_hex(32))"
    # macOS/Linux
    export JWT_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")

## Run

    python seed.py              # optional: creates the demo users and data
    python -m streamlit run app.py

Demo logins (fictional): `demo_ali` / `demo_sara`, password `DemoPass123`

## Tests

    python -m pytest -v

Unit tests need no database. Integration tests use isolated test data
and do not touch the demonstration database.

## CI

`.github/workflows/tests.yml` runs the tests on every push and pull request.
In GitHub, add an Actions repository secret `TEST_JWT_SECRET`
(a test-only value, 32+ characters). No real secret is committed.

## Architecture

| Layer | Folder | Responsibility |
|---|---|---|
| Presentation | `src/ui/` | Streamlit pages (auth, dashboard, planner) |
| Services | `src/auth/`, `src/services/` | Authentication, validation, budgets, analytics, export |
| Data access | `src/repositories/`, `src/db/` | SQLite queries, always filtered by user ID |

## Requirement traceability

| Requirement | Implementation | Tests |
|---|---|---|
| FR-01 Account management | `src/auth/service.py`, `src/auth/security.py` | `test_register_login_access`, `test_duplicate_and_wrong_password`, `test_password_hashing` |
| FR-02 JWT authentication | `src/auth/security.py` | `test_jwt_claims`, `test_valid_token`, `test_bad_tokens_rejected` |
| FR-03 Transactions | `src/services/finance.py` | `test_amounts_and_boundaries`, `test_to_paisa_*`, `test_save_transaction_*` |
| FR-04 Categories | `src/services/finance.py`, `src/repositories/finance_repository.py` | `test_cannot_use_another_users_category`, `test_save_category_requires_a_name` |
| FR-05 Budgets | `src/services/finance.py` | `test_budget_category_must_be_an_expense_category`, `test_duplicate_budget_is_rejected_but_editing_it_is_allowed` |
| FR-06 Calculations | `src/services/finance.py` | `test_summary_totals_categories_and_months`, `test_summary_empty_period`, `test_totals_date_filter_and_categories` |
| FR-07 Budget monitoring | `src/services/finance.py` | `test_status_boundaries`, `test_budget_utilization_levels`, `test_zero_limit_budget_is_handled_safely`, `test_budget_warnings_follow_stored_data` |
| FR-08 Analytics | `src/services/finance.py` | `test_weekly_totals_groups_by_monday_week`, `test_safe_per_day_*` |
| FR-09 Recurring transactions | `src/services/planning.py` | `test_month_end_rule`, `test_recurring_and_target_are_private` |
| FR-10 Dashboard and authorization | `src/ui/`, service ownership checks | `test_other_user_is_blocked`, `test_register_login_access` |
| FR-11 Export | `src/services/finance.py` | `test_summary_budget_and_export`, `test_export_csv_formats_amounts_and_blocks_formula_injection` |
| NFR-02/03 Maintainability, modularity | Layered folders above | Structure review |
| NFR-04 Reliability | `to_paisa`, `status`, validation in services | `test_to_paisa_rejects_invalid_amounts`, `test_status_boundaries` |
| NFR-05 Data integrity | `src/db/database.py`, repositories | `test_budget_warnings_follow_stored_data` |
| NFR-06 Portability | This README | Clean-environment run (CI) |
| NFR-08 Privacy | Ownership filter in every query | `test_budget_privacy`, `test_other_user_is_blocked`, `test_recurring_and_target_are_private` |
