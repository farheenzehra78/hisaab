"""Planner screen: savings target, remaining budget, what-if and recurring."""
from datetime import date

import streamlit as st

from src.services.finance import FinanceError, status, to_paisa
from src.services.planning import PlanningService
from src.ui.dashboard import rs


def show_planner(svc, token):
    plan, today = PlanningService(svc), date.today()

    st.subheader("🎯 Savings target this month")
    amount = st.text_input("Target (Rs)")
    if st.button("Save target"):
        plan.set_target(token, today, amount)
    progress = plan.target_progress(token, today)
    if progress:
        saved, target = progress
        st.progress(min(max(saved / target, 0.0), 1.0), text=f"{rs(saved)} of {rs(target)}")

    st.subheader("🧮 Remaining budget and what-if")
    spend = st.text_input("If I spend (Rs)", help="Nothing is saved")
    try:
        extra = to_paisa(spend) if spend else 0
    except FinanceError as error:
        extra = 0
        st.error(str(error))
    for b in svc.budgets(token):
        percent, label = status(b["spent"] + extra, b["limit_paisa"])
        st.write(f"{b['category'] or 'All expenses'} ({b['start_date']}): "
                 f"remaining {rs(b['limit_paisa'] - b['spent'])}, "
                 f"after spending: {percent}% {label}")

    st.subheader("🔁 Recurring transactions")
    names = {c["id"]: c["name"] for c in svc.categories(token)}
    if not names:
        return st.info("Add a category first.")
    with st.form("recurring"):
        category = st.selectbox("Category", list(names), format_func=names.get)
        value = st.text_input("Amount (Rs)")
        frequency = st.selectbox("Frequency", ["monthly", "weekly"])
        first = st.date_input("Next due date", today)
        if st.form_submit_button("Add recurring"):
            plan.add_recurring(token, category, value, frequency, first)
    for r in plan.recurring(token):
        label = f"Delete {r['category']} {rs(r['amount_paisa'])} {r['frequency']}"
        if st.button(label, key=f"rec{r['id']}"):
            plan.delete_recurring(token, r["id"])
            st.rerun()
    st.caption("Expected in the next 60 days (shown only, not added to totals)")
    st.dataframe([{"Date": u["date"], "Category": u["category"], "Amount": rs(u["amount_paisa"])}
                  for u in plan.upcoming(token, today)], hide_index=True)