"""Entry point: login, navigation bar, page routing. Run with: streamlit run app.py"""
import streamlit as st
from core.ui import inject_css, clear_temp

st.set_page_config(page_title="Worker Onboarding Digitizer", layout="wide",
                   initial_sidebar_state="collapsed")
inject_css()

user = st.session_state.get("user")
if not user:
    st.navigation([st.Page("views/login.py", title="Sign in")], position="hidden").run()
    st.stop()

pages = [st.Page("views/app_page.py", title="Upload", default=True),
         st.Page("views/review.py", title="Review"),
         st.Page("views/workers.py", title="Workers"),
         st.Page("views/attendance.py", title="Attendance"),
         st.Page("views/accuracy.py", title="Accuracy")]
if user["role"] == "admin":   # staff users never get the Admin page
    pages.append(st.Page("views/admin.py", title="Admin"))

# Streamlit's built-in nav turns into a sidebar on phones, so we hide it and draw our own bar.
# The bar is plain st.page_link buttons; CSS (core/ui.py) pins it to the bottom on phones and
# to the top on larger screens.
nav = st.navigation(pages, position="hidden")
with st.container(key="navbar"):
    for col, pg in zip(st.columns(len(pages), gap="small"), pages):
        with col:
            # the key tells the CSS which tab is open (Streamlit does not mark it in the page)
            with st.container(key=f"{'navcur' if pg.title == nav.title else 'navtab'}_{pg.url_path or 'home'}"):
                st.page_link(pg, label=pg.title)

with st.container(key="whoami"):
    who, out = st.columns([3, 1], vertical_alignment="center")
    who.caption(f"Signed in as **{user['name']}** ({user['role']})")
    if out.button("Log out", width="stretch", key="logout", type="tertiary"):
        clear_temp()   # delete uploaded documents before forgetting where they are
        st.session_state.clear()
        st.rerun()
nav.run()
