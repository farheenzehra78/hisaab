"""Streamlit screens. They only collect input and show results."""
from datetime import date

import streamlit as st
from src.ui.planner import show_planner
from src.ui.dashboard import show_dashboard
from src.services.finance import FinanceError


def rs(paisa):
    return f"Rs {paisa / 100:,.2f}"


def run(action):
    try:
        action()
    except FinanceError as error:
        st.error(str(error))
    else:
        st.rerun()


def pick(label, rows, text):
    options = {f"{text(r)} (#{r['id']})": r for r in rows}
    return options[st.selectbox(label, list(options))]


def date_range():
    left, right = st.columns(2)
    return (left.date_input("From", date.today().replace(month=1, day=1)),
            right.date_input("To", date.today()))


def categories_page(svc, token):
    with st.form("new_cat", clear_on_submit=True):
        name = st.text_input("Name")
        kind = st.selectbox("Type", ["expense", "income"])
        if st.form_submit_button("Add category"):
            run(lambda: svc.save_category(token, name, kind))
    rows = svc.categories(token)
    if not rows:
        return st.info("Add your first category.")
    st.dataframe([{"name": r["name"], "type": r["type"]} for r in rows])
    row = pick("Edit or delete", rows, lambda r: r["name"])
    new = st.text_input("New name", row["name"], key=f"cn{row['id']}")
    if st.button("Save name"):
        run(lambda: svc.save_category(token, new, row_id=row["id"]))
    if st.button("Delete category"):
        run(lambda: svc.delete(token, "categories", row["id"]))


def transaction_form(svc, token, cats, row=None):
    ids = [c["id"] for c in cats]
    names = {c["id"]: f"{c['name']} ({c['type']})" for c in cats}
    with st.form(f"tx{row['id'] if row else 'new'}"):
        cat = st.selectbox("Category", ids, format_func=names.get,
                           index=ids.index(row["category_id"]) if row else 0)
        amount = st.text_input("Amount (Rs)", str(row["amount_paisa"] / 100) if row else "")
        day = st.date_input("Date", date.fromisoformat(row["date"]) if row else date.today())
        note = st.text_input("Description", row["description"] if row else "")
        if st.form_submit_button("Save changes" if row else "Add transaction"):
            run(lambda: svc.save_transaction(token, cat, amount, day, note, row and row["id"]))


def transactions_page(svc, token):
    cats = svc.categories(token)
    if not cats:
        return st.info("Add a category first.")
    transaction_form(svc, token, cats)
    rows = svc.transactions(token, *date_range())
    if not rows:
        return st.info("No transactions in this period.")
    st.dataframe([{"date": r["date"], "type": r["type"], "category": r["category"],
                   "amount": rs(r["amount_paisa"]), "description": r["description"]} for r in rows])
    row = pick("Edit or delete", rows, lambda r: f"{r['date']} {r['category']} {rs(r['amount_paisa'])}")
    transaction_form(svc, token, cats, row)
    if st.button("Delete transaction"):
        run(lambda: svc.delete(token, "transactions", row["id"]))


def budgets_page(svc, token):
    names = {None: "All expenses"}
    names.update({c["id"]: c["name"] for c in svc.categories(token) if c["type"] == "expense"})
    with st.form("budget"):
        period = st.selectbox("Period", ["monthly", "weekly"])
        day = st.date_input("Any date in that period")
        cat = st.selectbox("Category", list(names), format_func=names.get)
        amount = st.text_input("Limit (Rs)")
        if st.form_submit_button("Add budget"):
            run(lambda: svc.save_budget(token, period, day, amount, cat))
    rows = svc.budgets(token)
    if not rows:
        return st.info("No budgets yet.")
    label = lambda b: f"{b['category'] or 'All expenses'}, {b['period']} from {b['start_date']}"
    for b in rows:
        st.write(f"{label(b)}: {rs(b['spent'])} of {rs(b['limit_paisa'])} "
                 f"({b['percent']}%) - **{b['status']}**")
        st.progress(min(b["percent"] / 100, 1.0))
    row = pick("Edit or delete", rows, label)
    new = st.text_input("New limit (Rs)", str(row["limit_paisa"] / 100), key=f"bl{row['id']}")
    if st.button("Save limit"):
        run(lambda: svc.save_budget(token, row["period"], date.fromisoformat(row["start_date"]),
                                    new, row["category_id"], row["id"]))
    if st.button("Delete budget"):
        run(lambda: svc.delete(token, "budgets", row["id"]))

def show_pages(svc, token):
    pages = {"📊 Dashboard": show_dashboard, "💸 Transactions": transactions_page,
             "🏷️ Categories": categories_page, "🎯 Budgets": budgets_page}
    st.sidebar.markdown("## Hisaab\nYour money, explained")
    choice = st.sidebar.radio("Menu", list(pages))
    st.header(choice)
    pages[choice](svc, token)