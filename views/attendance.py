"""Attendance: today's table for every worker, and a month view with overtime pay for one worker."""
import calendar
import streamlit as st
from core.attendance import (DAY_TYPES, clear_taps, day_type_of, get_day, get_pay_setting, hours_between, mark_in,
                             mark_out, month_days, now_ist, parse_amount, pay_summary, roster, save_field_values,
                             save_pay_setting, set_day_type, show_hours)
from core.config import load_companies
from core.db import session, FieldValue

ALL = "All companies"
WIDTHS = [0.6, 2.4, 1.5, 0.8, 1.8, 2.2, 1.4]   # No., Worker, Date, Day, State, In / Out, Hours


def tap(action):
    """Run one database action in its own session, from a button callback."""
    s = session()
    try:
        action(s)
    finally:
        s.close()


def do_in(wid):
    tap(lambda s: mark_in(s, wid, now_ist()))


def do_out(wid):
    tap(lambda s: mark_out(s, wid, now_ist()))


def do_clear(wid):
    tap(lambda s: clear_taps(s, wid, now_ist().date()))


def do_state(wid):
    tap(lambda s: set_day_type(s, wid, now_ist().date(), st.session_state[f"attstate_{wid}"]))


def open_worker(wid):
    st.session_state.att_worker = wid


def close_worker():
    st.session_state.pop("att_worker", None)


# ---------- today's table ----------
def today_view(s):
    today = now_ist().date()
    st.caption(f"Today is {today:%A, %d/%m/%Y}. The date is fixed; it cannot be changed here. "
               "Tap a worker's name to see the whole month.")
    companies = load_companies()
    chosen = st.selectbox("Company", [ALL] + companies, key="att_company")
    workers = roster(s, None if chosen == ALL else chosen, today)
    if not workers:
        st.info("No working workers to show. Add a worker on the Upload tab, or check the company filter.")
        return
    with st.container(key="atttable"):
        with st.container(key="atthead"):
            for col, title in zip(st.columns(WIDTHS), ["No.", "Worker", "Date", "Day", "State", "In / Out", "Hours"]):
                col.markdown(f"**{title}**")
        for n, w in enumerate(workers, 1):
            wid = w["id"]
            r = get_day(s, wid, today)
            typ = day_type_of(r, today)
            t_in, t_out = (r.in_time, r.out_time) if r else (None, None)
            hours = hours_between(t_in, t_out)
            cols = st.columns(WIDTHS, vertical_alignment="center")
            cols[0].markdown(str(n))
            with cols[1]:
                st.button(w["name"], key=f"attopen_{wid}", type="tertiary", on_click=open_worker, args=(wid,))
                if chosen == ALL and w["company"]:
                    st.caption(w["company"])
            cols[2].write(f"{today:%d/%m/%Y}")
            cols[3].write(f"{today:%a}")
            st.session_state[f"attstate_{wid}"] = typ   # the database is the truth, not an old widget value
            cols[4].selectbox("State", DAY_TYPES, key=f"attstate_{wid}", label_visibility="collapsed",
                              on_change=do_state, args=(wid,))
            with cols[5]:
                if t_in and t_out:
                    st.write(f"{t_in:%H:%M} - {t_out:%H:%M}")
                elif t_in:
                    st.caption(f"In at {t_in:%H:%M}")
                    st.button("Out", key=f"attout_{wid}", on_click=do_out, args=(wid,), width="stretch")
                elif typ == "Holiday":
                    st.caption("Holiday. Set the state to Working to record hours.")
                else:
                    st.button("In", key=f"attin_{wid}", on_click=do_in, args=(wid,), width="stretch")
            with cols[6]:
                if hours is not None:
                    st.write(show_hours(hours))
                    if typ == "Holiday":
                        st.caption("not counted")
                else:
                    st.write("working" if t_in else "–")   # a bare "-" would render as a bullet
                if t_in:
                    st.button("Clear", key=f"attclr_{wid}", type="tertiary", on_click=do_clear, args=(wid,))


# ---------- one worker, one month ----------
def month_view(s, wid):
    st.button("Back to today's table", on_click=close_worker, type="tertiary")
    f = {fv.field: fv.value for fv in s.query(FieldValue).filter_by(worker_id=wid)}
    st.subheader(f.get("name") or f"Worker #{wid}")
    if f.get("company"):
        st.caption(f"Company: {f['company']}")
    today = now_ist().date()
    months = [(today.year, today.month)]
    while len(months) < 12:
        y, m = months[-1]
        months.append((y, m - 1) if m > 1 else (y - 1, 12))
    ym = st.selectbox("Month", months, format_func=lambda m: f"{calendar.month_name[m[1]]} {m[0]}", key=f"attmonth_{wid}")
    days = month_days(s, wid, *ym)
    table = st.container()   # filled after the pay settings below, because overtime needs the usual hours

    st.subheader("Salary and overtime")
    saved_hours, saved_rate = get_pay_setting(s, wid)
    salary_text = st.text_input("Monthly salary", value=f.get("current_salary", ""), key=f"attsal_{wid}",
                                help="Taken from the bio-data form. Change it here to try a different figure; "
                                     "'Save' keeps it as the worker's current salary.")
    working_days = sum(1 for d in days if d["type"] == "Working")
    divide_days = st.number_input("Days to divide the salary by", min_value=0.0, step=1.0, value=float(working_days),
                                  key=f"attdiv_{wid}_{ym[0]}_{ym[1]}",
                                  help="Starts at this month's working days (Sundays are holidays unless set to Working).")
    hours_per_day = st.number_input("Usual hours per day", min_value=0.0, max_value=24.0, step=0.5,
                                    value=float(saved_hours), key=f"atthpd_{wid}")
    rate = st.number_input("Overtime pay rate (times the normal hourly pay)", min_value=0.0, step=0.25,
                           value=float(saved_rate), key=f"attrate_{wid}",
                           help="1 pays overtime at the normal hourly rate. Indian law often requires 2; ask the company.")
    salary = parse_amount(salary_text)
    if st.button("Save salary and settings", width="stretch", key=f"attsave_{wid}"):
        if salary_text.strip() and salary is None:
            st.error("Enter the salary as a number.")
        else:
            save_field_values(s, wid, {"current_salary": salary_text})
            save_pay_setting(s, wid, hours_per_day, rate)
            st.success("Saved. The salary is now this worker's current salary everywhere.")

    res = pay_summary([(d["type"], d["hours"]) for d in days], salary, divide_days, hours_per_day, rate)
    top, bottom = st.columns(2), st.columns(2)
    top[0].metric("Pay per hour", "-" if res["hourly"] is None else f"₹{res['hourly']:,.2f}")
    top[1].metric("Hours worked", show_hours(res["working_hours"]))
    bottom[0].metric("Overtime hours", show_hours(res["overtime_hours"]))
    bottom[1].metric("Overtime pay", "-" if res["overtime_pay"] is None else f"₹{res['overtime_pay']:,.2f}")
    if res["hourly"] is None:
        st.warning("Enter a salary, the days to divide by and the usual hours per day to see the pay.")
    else:
        st.caption(f"Pay per hour = salary / (days x hours per day) = {salary:,.2f} / ({divide_days:g} x {hours_per_day:g}). "
                   f"Overtime pay = overtime hours x pay per hour x {rate:g}.")
    st.caption("Overtime is the time above the usual hours on each Working day. Hours on a Holiday are shown "
               "but not counted.")

    rows = []
    for d in days:
        h, over = d["hours"], ""
        if d["type"] == "Working" and h:
            over = show_hours(max(0.0, h - hours_per_day))
        elif h:
            over = "not counted"
        if h is None and d["in"] and not d["out"]:
            note = "Out not recorded" if d["day"] < today else "In progress"
        else:
            note = show_hours(h) if h is not None else ""
        rows.append({"Date": f"{d['day']:%d/%m/%Y}", "Day": f"{d['day']:%a}", "State": d["type"],
                     "In": f"{d['in']:%H:%M}" if d["in"] else "", "Out": f"{d['out']:%H:%M}" if d["out"] else "",
                     "Hours": note, "Overtime": over})
    with table:
        st.dataframe(rows, hide_index=True, width="stretch", height=min(35 * len(rows) + 38, 600))


st.title("Attendance")
db = session()
try:
    wid = st.session_state.get("att_worker")
    if wid:
        month_view(db, wid)
    else:
        today_view(db)
finally:
    db.close()
