"""Smoke test: the app renders for admin and staff, and the login page renders signed out."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT = Path(__file__).resolve().parent.parent


def run(user=None):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    if user:
        at.session_state["user"] = user
    return at.run()


for label, user in [("signed out", None), ("staff", {"name": "hr", "role": "staff"}), ("admin", {"name": "admin", "role": "admin"})]:
    at = run(user)
    print(label, "exceptions:", [e.value for e in at.exception], "| title:", [t.value for t in at.title][:1])
for f in ["views/review.py", "views/workers.py", "views/accuracy.py", "views/admin.py"]:
    at = AppTest.from_file(str(ROOT / f), default_timeout=60)
    at.session_state["user"] = {"name": "admin", "role": "admin"}
    print(f, "exceptions:", [e.value for e in at.run().exception])
