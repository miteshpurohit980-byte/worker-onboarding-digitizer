"""End-to-end check: process a sample set (no handwriting), fill the rest by hand, save, view lists."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from streamlit.testing.v1 import AppTest
from core import samples, pipeline
from core.config import FIELDS, SLOTS

folder = [f for f in samples.list_sets() if f.name == (sys.argv[1] if len(sys.argv) > 1 else "demo_A_consistent")][0]
paths = samples.load_set(folder); paths["form"] = []
res = pipeline.process(paths); res["paths"] = {}
ADMIN = {"name": "admin", "role": "admin"}
at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90)
at.session_state["user"] = ADMIN
at.session_state["batch"] = res
at.run().switch_page("views/review.py").run()
assert not at.exception, at.exception
filled = 0
for key, kind, *_ in [(f[0], f[2]) for f in FIELDS]:
    if key in ("company", "marital_status", "remark"):
        continue   # dropdowns, set below
    t = at.text_input(key=f"in_{key}")
    if not t.value:
        t.set_value("01/01/2026" if kind == "date" else "test"); filled += 1
at.selectbox(key="in_company").set_value("ABC")
at.selectbox(key="in_marital_status").set_value("Married")
at.run()
print("typed by hand:", filled, "| save disabled:", [b.disabled for b in at.button if b.label == "Save worker"])
[c for c in at.checkbox if c.label.startswith("Worker has given")][0].check().run()
btn = [b for b in at.button if b.label == "Save worker"][0]
print("save enabled after consent:", not btn.disabled)
btn.click().run()
print("exceptions:", [e.value for e in at.exception], "| success:", [s.value for s in at.success])
for p in ("views/workers.py", "views/accuracy.py"):
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    a.session_state["user"] = ADMIN
    a.run().switch_page(p).run()
    print(p, "exceptions:", [e.value for e in a.exception])
