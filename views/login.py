"""Login page (demo users, see config/users.json and the README)."""
import streamlit as st
from core import auth

with st.container(key="logincard"):
    st.title("Worker Onboarding Digitizer")
    st.caption("Sign in to continue.")
    with st.form("login"):
        u = st.text_input("Username", autocomplete="username")
        p = st.text_input("Password", type="password", autocomplete="current-password")
        go = st.form_submit_button("Sign in", type="primary", width="stretch")
    if go:
        role = auth.check(u, p)
        if role:
            st.session_state.user = {"name": u.strip().lower(), "role": role}
            st.rerun()
        else:
            st.error("Wrong username or password.")
    st.caption("Demo build v1.1: the demo users are listed in the README.")
