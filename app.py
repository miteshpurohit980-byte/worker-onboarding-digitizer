"""Entry point: login, top navigation, page routing. Run with: streamlit run app.py"""
import streamlit as st
from core.ui import inject_css

st.set_page_config(page_title="Worker Onboarding Digitizer", page_icon="📋", layout="wide",
                   initial_sidebar_state="collapsed")
inject_css()

user = st.session_state.get("user")
if not user:
    st.navigation([st.Page("views/login.py", title="Sign in")], position="hidden").run()
    st.stop()

pages = [st.Page("views/app_page.py", title="App", icon="📋", default=True),
         st.Page("views/review.py", title="Review", icon="✅"),
         st.Page("views/workers.py", title="Workers", icon="👷"),
         st.Page("views/accuracy.py", title="Accuracy", icon="📊")]
if user["role"] == "admin":   # staff users never get the Admin page
    pages.append(st.Page("views/admin.py", title="Admin", icon="⚙️"))
nav = st.navigation(pages, position="top")

who, out = st.columns([4, 1], vertical_alignment="center")
who.caption(f"Signed in as **{user['name']}** ({user['role']})")
if out.button("Log out", width="stretch"):
    st.session_state.clear()
    st.rerun()
nav.run()
