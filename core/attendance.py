"""Attendance: who is on the roster, In/Out taps, day type, and the overtime pay sums.

Rules (decided with the user):
- Today's date and every tap time use India time (a fixed +05:30 offset: India has no daylight saving, and the
  hosted app runs on UTC, so the server clock must never decide the date).
- A day is Working or Holiday. Sundays default to Holiday; anyone can set a Sunday to Working.
- Hours are counted only on Working days. Overtime is the hours above the usual hours per day, per day.
- Hourly pay = monthly salary / (days to divide by x usual hours per day). The user enters all three.
- shortcut: one In and one Out per calendar day, so a night shift that ends after midnight is not supported;
  its Out would have to be recorded as a new day. Upgrade when a company runs night shifts.
"""
import calendar
import re
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError
from .db import Attendance, FieldValue, PaySetting, Worker
from .employment import effective_remark

IST = timezone(timedelta(hours=5, minutes=30))
DAY_TYPES = ["Working", "Holiday"]
DEFAULT_HOURS, DEFAULT_MULTIPLIER = 8.0, 1.0


def now_ist():
    return datetime.now(IST).replace(tzinfo=None)


def default_day_type(day):
    return "Holiday" if day.weekday() == 6 else "Working"


def hours_between(t_in, t_out):
    """Hours worked, or None when either tap is missing or Out is before In."""
    if t_in is None or t_out is None or t_out < t_in:
        return None
    return round((t_out - t_in).total_seconds() / 3600, 2)


def parse_amount(text):
    """'15250/-' -> 15250.0, '15,250.50' -> 15250.5, '' or 'abc' -> None."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text or "")
    return float(m.group().replace(",", "")) if m else None


def show_hours(h):
    """8.5 -> '8h 30m'."""
    if h is None:
        return "-"
    total = round(h * 60)
    return f"{total // 60}h {total % 60:02d}m"


# ---------- pay sums (pure) ----------
def pay_summary(days, salary, divide_days, hours_per_day, multiplier):
    """days: list of (day_type, hours or None). Returns dict with working_hours, overtime_hours,
    hourly (None when salary, days or hours are missing or zero) and overtime_pay."""
    worked = [h for t, h in days if t == "Working" and h]
    overtime = sum(max(0.0, h - hours_per_day) for h in worked)
    hourly = None
    if salary is not None and divide_days and hours_per_day and divide_days > 0 and hours_per_day > 0:
        hourly = salary / (divide_days * hours_per_day)
    pay = round(overtime * hourly * (multiplier or 0), 2) if hourly is not None else None
    return {"working_hours": round(sum(worked), 2), "overtime_hours": round(overtime, 2),
            "hourly": None if hourly is None else round(hourly, 2), "overtime_pay": pay}


# ---------- roster ----------
def roster(s, company=None, today=None):
    """Workers to mark today: remark Working (Left and On Leave are skipped), oldest first.
    company=None means every company. Workers saved without a company only show under 'all'."""
    today = today or now_ist().date()
    want = ["name", "company", "remark", "end_date", "current_salary"]
    fields = {}
    for fv in s.query(FieldValue).filter(FieldValue.field.in_(want)):
        fields.setdefault(fv.worker_id, {})[fv.field] = fv.value
    out = []
    for w in s.query(Worker).order_by(Worker.id):
        f = fields.get(w.id, {})
        if effective_remark(f.get("remark"), f.get("end_date"), today) != "Working":
            continue
        if company and f.get("company") != company:
            continue
        out.append({"id": w.id, "name": f.get("name") or f"Worker #{w.id}", "company": f.get("company") or "",
                    "salary": f.get("current_salary") or ""})
    return out


# ---------- taps and day type ----------
def _row(s, worker_id, day):
    r = s.query(Attendance).filter_by(worker_id=worker_id, day=day).first()
    if r is None:
        r = Attendance(worker_id=worker_id, day=day)
        s.add(r)
        try:
            s.flush()
        except IntegrityError:   # another tap created the row a moment ago
            s.rollback()
            r = s.query(Attendance).filter_by(worker_id=worker_id, day=day).one()
    return r


def get_day(s, worker_id, day):
    return s.query(Attendance).filter_by(worker_id=worker_id, day=day).first()


def day_type_of(row, day):
    return (row.day_type if row is not None and row.day_type else None) or default_day_type(day)


def mark_in(s, worker_id, now):
    """In is recorded once per day; a second tap changes nothing."""
    r = _row(s, worker_id, now.date())
    if r.in_time is None and day_type_of(r, now.date()) == "Working":
        r.in_time = now
    s.commit()


def mark_out(s, worker_id, now):
    """Out needs an In first and is recorded once."""
    r = _row(s, worker_id, now.date())
    if r.in_time is not None and r.out_time is None and now >= r.in_time:
        r.out_time = now
    s.commit()


def clear_taps(s, worker_id, day):
    r = get_day(s, worker_id, day)
    if r is not None:
        r.in_time = r.out_time = None
        s.commit()


def set_day_type(s, worker_id, day, value):
    """Stores an override only when it differs from the default for that weekday."""
    if value not in DAY_TYPES:
        return
    r = _row(s, worker_id, day)
    r.day_type = None if value == default_day_type(day) else value
    s.commit()


def month_days(s, worker_id, year, month):
    """One dict per calendar day of the month: day, type, in_time, out_time, hours."""
    last = calendar.monthrange(year, month)[1]
    rows = {r.day: r for r in s.query(Attendance).filter(
        Attendance.worker_id == worker_id, Attendance.day >= date(year, month, 1), Attendance.day <= date(year, month, last))}
    out = []
    for n in range(1, last + 1):
        d = date(year, month, n)
        r = rows.get(d)
        t_in, t_out = (r.in_time, r.out_time) if r else (None, None)
        out.append({"day": d, "type": day_type_of(r, d), "in": t_in, "out": t_out, "hours": hours_between(t_in, t_out)})
    return out


# ---------- per-worker settings ----------
def get_pay_setting(s, worker_id):
    p = s.get(PaySetting, worker_id)
    return (p.hours_per_day, p.ot_multiplier) if p else (DEFAULT_HOURS, DEFAULT_MULTIPLIER)


def save_pay_setting(s, worker_id, hours_per_day, multiplier):
    p = s.get(PaySetting, worker_id) or PaySetting(worker_id=worker_id)
    p.hours_per_day, p.ot_multiplier = hours_per_day, multiplier
    s.add(p)
    s.commit()


def save_field_values(s, worker_id, values):
    """Typed-by-hand values for a saved worker (salary, PF, ESIC). Creates the row for workers saved
    before the field existed; an empty value becomes status 'missing'."""
    for field, value in values.items():
        value = (value or "").strip()
        fv = s.query(FieldValue).filter_by(worker_id=worker_id, field=field).first()
        if fv is None:
            fv = FieldValue(worker_id=worker_id, field=field, confidence=0.0)
            s.add(fv)
        fv.value, fv.source, fv.status = value, ("manual" if value else None), ("manual" if value else "missing")
    s.commit()
