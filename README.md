# Hisaab: personal finance manager

Needs Python 3.12.

    python -m venv .venv
    # Windows PowerShell:  .venv\Scripts\Activate.ps1
    # macOS/Linux:         source .venv/bin/activate
    pip install -r requirements.txt

Set a secret of 32+ random characters (never commit it):

    # PowerShell
    $env:JWT_SECRET = python -c "import secrets; print(secrets.token_hex(32))"
    # macOS/Linux
    export JWT_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")

Run and test:

    streamlit run app.py
    python -m pytest -v

CI: in GitHub, add an Actions repository secret `TEST_JWT_SECRET`
(a test-only value, 32+ characters).

Demo data (after setting JWT_SECRET): `python seed.py`
Demo logins (fictional): demo_ali / demo_sara, password DemoPass123
