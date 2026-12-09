"""UI regression tests with Streamlit's AppTest. Made-up data, temporary database."""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from core import config, db, merge

ROOT = Path(__file__).resolve().parent.parent
ADMIN = {"name": "admin", "role": "admin"}


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(config, "UPLOADS", tmp_path / "uploads")


def batch(**values):
    cands = [{"field": k, "value": v, "source": "aadhaar", "source_document": "aadhaar#1", "confidence": 0.6, "via": "ocr"}
             for k, v in values.items()]
    return {"fields": merge.merge(cands), "candidates": cands, "warnings": [], "crops": {}, "photo": None,
            "images": {}, "paths": {}}


def page(name, user=ADMIN, **state):
    at = AppTest.from_file(str(ROOT / "views" / name), default_timeout=60)
    for k, v in {"user": user, **state}.items():
        at.session_state[k] = v
    return at.run()


def test_review_renders_labels_as_html_not_text():
    at = page("review.py", batch=batch(name="Test Person"))
    assert not at.exception
    assert all(m.allow_html for m in at.markdown if "<span" in m.value)
    assert at.text_input(key="in_name").value == "Test Person"


def test_review_keeps_edits_when_the_page_is_reopened():
    b = batch(name="Test Person")
    page("review.py", batch=b).text_input(key="in_name").input("Corrected Name").run()
    assert page("review.py", batch=b).text_input(key="in_name").value == "Corrected Name"


def test_staff_cannot_reveal_aadhaar():
    s = db.session()
    w = db.Worker(consent=True)
    s.add(w)
    s.flush()
    s.add(db.FieldValue(worker_id=w.id, field="aadhaar_no", value="123412341234", status="manual"))
    s.commit()
    s.close()
    staff = page("workers.py", user={"name": "hr", "role": "staff"})
    assert not any("full Aadhaar" in c.label for c in staff.checkbox)
    assert not any("123412341234" in m.value for m in staff.markdown)
    assert any("full Aadhaar" in c.label for c in page("workers.py").checkbox)


def test_worker_details_escape_typed_text():
    s = db.session()
    w = db.Worker(consent=True)
    s.add(w)
    s.flush()
    s.add(db.FieldValue(worker_id=w.id, field="name", value="<img src=x onerror=alert(1)>", status="manual"))
    s.commit()
    s.close()
    cards = [m.value for m in page("workers.py").markdown if "kvgrid" in m.value]
    assert cards and not any("<img" in c for c in cards) and any("&lt;img" in c for c in cards)
