"""Fictional demo data. Run once: python seed.py"""
import os
from datetime import date

from src.auth.service import AuthError, AuthService
from src.db.database import init_db
from src.repositories.finance_repository import FinanceRepository
from src.repositories.user_repository import UserRepository
from src.services.finance import FinanceService

db = os.getenv("HISAAB_DB", "hisaab.db")
init_db(db)
auth = AuthService(UserRepository(db), os.environ["JWT_SECRET"])
svc = FinanceService(FinanceRepository(db), auth)

for number, user in enumerate(["demo_ali", "demo_sara"]):
    try:
        auth.register(user, "DemoPass123")
    except AuthError:
        print(user, "already exists, skipped")
        continue
    token = auth.login(user, "DemoPass123")
    salary = svc.save_category(token, "Salary (fictional)", "income")
    costs = {name: svc.save_category(token, name, "expense") for name in ["Food", "Transport", "Bills"]}
    today = date.today()
    for back in range(3):
        index = today.year * 12 + today.month - 1 - back
        day = date(index // 12, index % 12 + 1, 1)
        svc.save_transaction(token, salary, 60000 + number * 10000, day, "Demo salary")
        for i, cat in enumerate(costs.values()):
            svc.save_transaction(token, cat, 4000 + i * 1500 + back * 300 + number * 500, day, "Demo expense")
    svc.save_budget(token, "monthly", today, 4500, costs["Food"])
    print("Created", user)
