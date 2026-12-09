"""Attendance, pay sums, PF/ESIC and company-first flow. Made-up workers and a temporary database."""
from datetime import date, datetime
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from core import attendance as A, config, db

ROOT = Path(__file__).resolve().parent.parent
ADMIN = {"name": "admin", "role": "admin"}
WED = datetime(2026, 12, 9, 10, 0)    # a Wednesday
SUN = datetime(2026, 12, 13, 10, 0)   # a Sunday


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(config, "UPLOADS", tmp_path / "uploads")


@pytest.fixture
def clock(monkeypatch):
    now = [WED]
    monkeypatch.setattr(A, "now_ist", lambda: now[0])
    return now


def add_worker(name="Test Worker", company="ABC", remark="Working", end_date="", salary="15250/-"):
    s = db.session()
    w = db.Worker(consent=True)
    s.add(w)
    s.flush()
    for k, v in {"name": name, "company": company, "remark": remark, "end_date": end_date, "current_salary": salary}.items():
        s.add(db.FieldValue(worker_id=w.id, field=k, value=v, status="manual", source="manual", confidence=0))
    s.commit()
    wid = w.id
    s.close()
    return wid


# ---------- pure helpers ----------
def test_sunday_is_a_holiday_by_default():
    assert A.default_day_type(date(2026, 12, 13)) == "Holiday"
    assert A.default_day_type(date(2026, 12, 9)) == "Working"


def test_hours_and_display():
    assert A.hours_between(datetime(2026, 12, 9, 9, 0), datetime(2026, 12, 9, 17, 30)) == 8.5
    assert A.hours_between(datetime(2026, 12, 9, 9, 0), None) is None
    assert A.hours_between(datetime(2026, 12, 9, 9, 0), datetime(2026, 12, 9, 8, 0)) is None   # Out before In
    assert A.show_hours(8.5) == "8h 30m" and A.show_hours(None) == "-" and A.show_hours(0) == "0h 00m"


def test_salary_text_is_read_as_a_number():
    assert A.parse_amount("15250/-") == 15250
    assert A.parse_amount("15,250.50") == 15250.5
    assert A.parse_amount("Rs. 9000") == 9000
    assert A.parse_amount("") is None and A.parse_amount("abc") is None and A.parse_amount(None) is None


def test_pay_summary_numbers():
    # 26 days x 8 h = 208 h; 20800 / 208 = 100 per hour. Two long days, one short day, one holiday day.
    days = [("Working", 10.0), ("Working", 9.5), ("Working", 6.0), ("Holiday", 5.0), ("Working", None)]
    r = A.pay_summary(days, 20800, 26, 8, 1)
    assert r["hourly"] == 100.0
    assert r["working_hours"] == 25.5          # the 5 h on a Holiday is not counted
    assert r["overtime_hours"] == 3.5          # 2 + 1.5, and the short day does not cancel them
    assert r["overtime_pay"] == 350.0
    assert A.pay_summary(days, 20800, 26, 8, 2)["overtime_pay"] == 700.0


def test_pay_summary_never_divides_by_zero_or_crashes_without_a_salary():
    days = [("Working", 10.0)]
    for salary, divide, hours in [(None, 26, 8), (20800, 0, 8), (20800, 26, 0)]:
        r = A.pay_summary(days, salary, divide, hours, 1)
        assert r["hourly"] is None and r["overtime_pay"] is None
    assert A.pay_summary([], 20800, 26, 8, 1)["overtime_pay"] == 0.0


# ---------- database ----------
def test_in_and_out_are_recorded_once_and_out_needs_in():
    wid = add_worker()
    s = db.session()
    A.mark_out(s, wid, WED)                                   # no In yet: nothing happens
    assert A.get_day(s, wid, WED.date()).out_time is None
    A.mark_in(s, wid, WED)
    A.mark_in(s, wid, datetime(2026, 12, 9, 11, 0))           # second tap changes nothing
    assert A.get_day(s, wid, WED.date()).in_time == WED
    A.mark_out(s, wid, datetime(2026, 12, 9, 18, 0))
    A.mark_out(s, wid, datetime(2026, 12, 9, 19, 0))
    r = A.get_day(s, wid, WED.date())
    assert r.out_time == datetime(2026, 12, 9, 18, 0)
    assert s.query(db.Attendance).count() == 1
    A.clear_taps(s, wid, WED.date())
    assert A.get_day(s, wid, WED.date()).in_time is None
    s.close()


def test_a_holiday_blocks_in_until_set_to_working():
    wid = add_worker()
    s = db.session()
    A.mark_in(s, wid, SUN)
    assert A.get_day(s, wid, SUN.date()).in_time is None      # Sunday defaults to Holiday
    A.set_day_type(s, wid, SUN.date(), "Working")
    A.mark_in(s, wid, SUN)
    assert A.get_day(s, wid, SUN.date()).in_time == SUN
    A.set_day_type(s, wid, SUN.date(), "Holiday")             # back to the default stores no override
    assert A.get_day(s, wid, SUN.date()).day_type is None
    s.close()


def test_a_weekday_can_be_made_a_holiday():
    wid = add_worker()
    s = db.session()
    A.set_day_type(s, wid, WED.date(), "Holiday")
    assert A.day_type_of(A.get_day(s, wid, WED.date()), WED.date()) == "Holiday"
    A.mark_in(s, wid, WED)
    assert A.get_day(s, wid, WED.date()).in_time is None
    s.close()


def test_roster_skips_left_and_on_leave_and_filters_by_company():
    a = add_worker("A Worker", "ABC")
    add_worker("B Worker", "XYZ")
    add_worker("Gone", "ABC", remark="Left")
    add_worker("Away", "ABC", remark="On Leave")
    add_worker("Ended", "ABC", end_date="01/12/2026")         # end date reached: Left automatically
    s = db.session()
    assert [w["name"] for w in A.roster(s, None, WED.date())] == ["A Worker", "B Worker"]
    assert [w["id"] for w in A.roster(s, "ABC", WED.date())] == [a]
    s.close()


def test_month_days_cover_the_whole_month_with_sundays_off():
    wid = add_worker()
    s = db.session()
    A.mark_in(s, wid, WED)
    A.mark_out(s, wid, datetime(2026, 12, 9, 18, 30))
    days = A.month_days(s, wid, 2026, 12)
    assert len(days) == 31
    assert sum(1 for d in days if d["type"] == "Holiday") == 4          # Dec 6, 13, 20, 27
    assert days[8]["hours"] == 8.5 and days[0]["hours"] is None
    s.close()


def test_saving_salary_pf_and_esic_creates_missing_rows():
    wid = add_worker()
    s = db.session()
    A.save_field_values(s, wid, {"current_salary": " 18000 ", "pf_no": "MH/BAN/123", "esic_no": ""})
    got = {fv.field: (fv.value, fv.status) for fv in s.query(db.FieldValue).filter_by(worker_id=wid)}
    assert got["current_salary"] == ("18000", "manual")
    assert got["pf_no"] == ("MH/BAN/123", "manual")        # a worker saved before PF existed gets a new row
    assert got["esic_no"] == ("", "missing")
    assert s.query(db.FieldValue).filter_by(worker_id=wid, field="current_salary").count() == 1
    A.save_pay_setting(s, wid, 9.0, 2.0)
    assert A.get_pay_setting(s, wid) == (9.0, 2.0)
    assert A.get_pay_setting(s, wid + 1) == (8.0, 1.0)     # defaults
    s.close()


# ---------- pages ----------
def run_page(name="attendance.py", **state):
    at = AppTest.from_file(str(ROOT / "views" / name), default_timeout=60)
    for k, v in {"user": ADMIN, **state}.items():
        at.session_state[k] = v
    return at.run()


def open_keys(at):
    return {b.key for b in at.button if b.key and b.key.startswith("attopen_")}


def test_today_table_taps_record_times_in_india_time(clock):
    wid = add_worker("Asha Devi")
    at = run_page()
    assert not at.exception
    assert f"attopen_{wid}" in open_keys(at)
    at.button(key=f"attin_{wid}").click().run()
    s = db.session()
    assert A.get_day(s, wid, WED.date()).in_time == WED
    s.close()
    clock[0] = datetime(2026, 12, 9, 18, 15)
    at = run_page()
    assert not any(b.key == f"attin_{wid}" for b in at.button)       # In is gone once recorded
    at.button(key=f"attout_{wid}").click().run()
    s = db.session()
    row = A.get_day(s, wid, WED.date())
    assert A.hours_between(row.in_time, row.out_time) == 8.25
    s.close()
    assert not at.exception


def test_sunday_row_has_no_in_button_until_state_is_working(clock):
    clock[0] = SUN
    wid = add_worker()
    at = run_page()
    assert not any(b.key == f"attin_{wid}" for b in at.button)
    at.selectbox(key=f"attstate_{wid}").set_value("Working").run()
    assert any(b.key == f"attin_{wid}" for b in at.button)


def test_company_filter_limits_the_rows(clock):
    a, b = add_worker("A Worker", "ABC"), add_worker("B Worker", "XYZ")
    at = run_page()
    assert open_keys(at) == {f"attopen_{a}", f"attopen_{b}"}
    at.selectbox(key="att_company").set_value("XYZ").run()
    assert open_keys(at) == {f"attopen_{b}"}


def test_month_view_shows_pay_and_saves_settings(clock):
    wid = add_worker("Asha Devi", salary="20800")
    s = db.session()
    A.mark_in(s, wid, WED)
    A.mark_out(s, wid, datetime(2026, 12, 9, 20, 0))             # 10 h: 2 h overtime
    s.close()
    at = run_page(att_worker=wid)
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Overtime hours"] == "2h 00m"
    assert at.number_input(key=f"attdiv_{wid}_2026_12").value == 27.0       # Dec 2026: 31 days minus 4 Sundays
    at.number_input(key=f"attdiv_{wid}_2026_12").set_value(26.0).run()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Pay per hour"] == "₹100.00" and metrics["Overtime pay"] == "₹200.00"
    at.number_input(key=f"attrate_{wid}").set_value(2.0).run()
    assert {m.label: m.value for m in at.metric}["Overtime pay"] == "₹400.00"
    at.text_input(key=f"attsal_{wid}").set_value("24960").run()
    at.button(key=f"attsave_{wid}").click().run()
    s = db.session()
    assert A.get_pay_setting(s, wid) == (8.0, 2.0)
    assert s.query(db.FieldValue).filter_by(worker_id=wid, field="current_salary").one().value == "24960"
    s.close()


def test_month_view_without_a_salary_does_not_crash(clock):
    wid = add_worker(salary="")
    at = run_page(att_worker=wid)
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Pay per hour"] == "-"


def test_clicking_a_name_opens_the_month_and_back_returns(clock):
    wid = add_worker("Asha Devi")
    at = run_page()
    at.button(key=f"attopen_{wid}").click().run()
    assert at.session_state["att_worker"] == wid
    assert any(s.value == "Salary and overtime" for s in at.subheader)
    [b for b in at.button if b.label == "Back to today's table"][0].click().run()
    assert "att_worker" not in at.session_state


def test_upload_asks_for_the_company_first():
    at = run_page("app_page.py")
    assert at.selectbox(key="up_company").options == ["Select company", "ABC", "XYZ"]
    [b for b in at.button if b.label == "Read sample"][0].click().run()
    assert any("Choose the company first" in w.value for w in at.warning)


def test_review_has_pf_esic_and_needs_a_company():
    from test_ui import batch   # pytest puts tests/ on sys.path
    at = run_page("review.py", batch=batch(name="Asha Devi"))
    assert not at.exception
    assert at.text_input(key="in_pf_no").value == "" and at.text_input(key="in_esic_no").value == ""
    assert any(s.label == "Company *" for s in at.selectbox)
    required_msg = [e.value for e in at.error if "Required fields" in e.value][0]
    assert "Company" in required_msg
    at.selectbox(key="in_company").set_value("ABC").run()
    assert "Company" not in [e.value for e in at.error if "Required fields" in e.value][0]
