"""Dashboard screen: cards, charts, budget health and export."""
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from src.services.finance import period_range, safe_per_day, weekly_totals

COLORS = ["#0F766E", "#F59E0B", "#6366F1", "#EF4444", "#0EA5E9", "#84CC16"]
ICONS = {"OK": "🟢", "Caution": "🟡", "Over budget": "🔴"}


def rs(paisa):
    return f"Rs {paisa / 100:,.0f}"


def show_dashboard(svc, token):
    today = date.today()
    month_start, month_end = period_range("monthly", today)
    left, right = st.columns(2)
    start = left.date_input("From", month_start)
    end = right.date_input("To", month_end)
    now = svc.summary(token, start, end)
    previous = svc.summary(token, start - (end - start) - timedelta(days=1),
                           start - timedelta(days=1))

    st.markdown("<div style='padding:18px 22px;border-radius:16px;color:white;"
                "background:linear-gradient(90deg,#0F766E,#1D4ED8,#6D28D9)'>"
                "<b style='font-size:24px'>💰 Your money at a glance</b><br>"
                f"{start:%d %b %Y} to {end:%d %b %Y}</div>", unsafe_allow_html=True)

    rate = f"{now['net'] * 100 / now['income']:.0f}%" if now["income"] else "No income"
    change = {k: f"{(now[k] - previous[k]) / 100:+,.0f} vs previous"
              for k in ["income", "expense", "net"]}
    cards = [("💵 Income", rs(now["income"]), change["income"], "#047857"),
             ("🛒 Expenses", rs(now["expense"]), change["expense"], "#B91C1C"),
             ("🏦 Net savings", rs(now["net"]), change["net"], "#1D4ED8"),
             ("📈 Savings rate", rate, "of income", "#6D28D9")]
    for column, (title, value, note, color) in zip(st.columns(4), cards):
        column.markdown(
            f"<div style='background:{color};color:white;padding:16px;border-radius:16px;"
            f"margin:14px 0'>{title}<br><b style='font-size:26px'>{value}</b><br>"
            f"<small>{note}</small></div>", unsafe_allow_html=True)

    st.subheader("Budget health")
    budgets = []
    for b in svc.budgets(token):
        first, last = period_range(b["period"], date.fromisoformat(b["start_date"]))
        if first <= today <= last:
            budgets.append((b, last))
    if not budgets:
        st.info("No budget covers today. Add one on the Budgets page.")
    for b, last in budgets:
        with st.container(border=True):
            st.markdown(f"{ICONS[b['status']]} **{b['category'] or 'All expenses'}** "
                        f"({b['period']}): {b['status']}")
            st.progress(min(b["percent"] / 100, 1.0),
                        text=f"{rs(b['spent'])} of {rs(b['limit_paisa'])} ({b['percent']}%)")
            daily = safe_per_day(b["limit_paisa"], b["spent"], today, last)
            st.caption(f"Safe to spend: {rs(daily)} per day until {last:%d %b}")

    left, right = st.columns(2)
    with left:
        st.subheader("Where money goes")
        if now["by_category"]:
            frame = pd.DataFrame({"Category": list(now["by_category"]),
                                  "Rs": [v / 100 for v in now["by_category"].values()]})
            st.altair_chart(alt.Chart(frame).mark_arc(innerRadius=60).encode(
                theta="Rs:Q", tooltip=["Category", "Rs"],
                color=alt.Color("Category:N", scale=alt.Scale(range=COLORS))))
        else:
            st.info("No expenses in this period.")
    with right:
        st.subheader("Last 6 months")
        months = svc.summary(token, month_start - timedelta(days=160), month_end)["by_month"]
        rows = [{"Month": m, "Type": kind, "Rs": value / 100}
                for m, totals in months.items() for kind, value in totals.items()]
        if rows:
            st.altair_chart(alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
                x="Month:O", xOffset="Type:N", y="Rs:Q", tooltip=["Month", "Type", "Rs"],
                color=alt.Color("Type:N", scale=alt.Scale(domain=["income", "expense"],
                                                          range=COLORS[:2]))))
        else:
            st.info("Add transactions to see the trend.")

    st.subheader("Recent transactions")
    recent = svc.transactions(token, start, end)[:5]
    st.dataframe([{"Date": t["date"], "Category": t["category"], "Type": t["type"],
                   "Amount": rs(t["amount_paisa"])} for t in recent], hide_index=True)
    st.download_button("Download CSV report", svc.export_csv(token, start, end),
                       "hisaab_report.csv", "text/csv", type="primary")

    st.subheader("Weekly summary")
    weeks = weekly_totals(svc.transactions(token, start, end))
    st.dataframe([{"Week from": week, "Income": rs(v["income"]), "Expense": rs(v["expense"])}
                  for week, v in weeks.items()], hide_index=True)