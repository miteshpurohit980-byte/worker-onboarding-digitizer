"""POC-level login. Demo users live in config/users.json (plain text, on purpose: this is a demo,
not real security). A real deployment needs hashed passwords or single sign-on."""
import json
from .config import ROOT

USERS_FILE = ROOT / "config" / "users.json"


def load_users():
    return json.loads(USERS_FILE.read_text())


def check(username, password):
    """Returns the role ('admin' or 'staff') or None."""
    u = load_users().get((username or "").strip().lower())
    if u and password == u["password"]:
        return u["role"]
    return None
