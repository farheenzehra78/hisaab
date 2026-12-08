"""Presentation layer only: no SQL and no business rules here."""
import os

import streamlit as st

from src.repositories.finance_repository import FinanceRepository
from src.services.finance import FinanceError, FinanceService
from src.ui.pages import show_pages

from src.auth.service import AuthError, AuthService
from src.db.database import init_db
from src.repositories.user_repository import UserRepository

DB_PATH = os.getenv("HISAAB_DB", "hisaab.db")

st.set_page_config(page_title="Hisaab", page_icon="💰", layout="wide")

secret = os.getenv("JWT_SECRET", "")
if len(secret) < 32:
    st.error("Set JWT_SECRET (32+ characters), then restart. See README.")
    st.stop()

init_db(DB_PATH)
auth = AuthService(UserRepository(DB_PATH), secret)

if "token" in st.session_state:
    try:
        auth.require_user(st.session_state.token)
    except AuthError as error:
        del st.session_state.token
        st.warning(str(error))
    else:
        if st.sidebar.button("Log out"):
            del st.session_state.token
            st.rerun()
        try:
            show_pages(FinanceService(FinanceRepository(DB_PATH), auth), st.session_state.token)
        except (FinanceError, AuthError) as error:
            st.error(str(error))
        st.stop()

mode = st.radio("Account", ["Log in", "Register"], horizontal=True)
with st.form("account"):
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    submitted = st.form_submit_button(mode)

if submitted:
    try:
        if mode == "Register":
            auth.register(username, password)
            st.success("Account created. Now log in.")
        else:
            st.session_state.token = auth.login(username, password)
            st.rerun()
    except AuthError as error:
        st.error(str(error))
