"""Worker list: search, filters, CSV export, detail view. Full Aadhaar and documents are admin only."""
import html
import pandas as pd
import streamlit as st
from pathlib import Path
from core.db import session, Worker, FieldValue, Document
from core.config import FIELDS, FIELD_BY_KEY
from core.ui import chip, mask_aadhaar
from core.employment import effective_remark
from core.pdf import build_pdf, SECTIONS, FULL_WIDTH
from core.config import REMARKS
from core.attendance import parse_amount, save_field_values

st.title("Workers")
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
s = session()
rows = {}
for fv in s.query(FieldValue).all():
    rows.setdefault(fv.worker_id, {})[fv.field] = fv
workers = s.query(Worker).order_by(Worker.id.desc()).all()
if not workers:
    s.close()
    st.info("No saved workers yet.")
    st.page_link("views/app_page.py", label="Add the first worker")
    st.stop()

def value(f, k):
    v = f[k].value if k in f else ""
    if k == "remark":    # Left is automatic once the end date is reached
        v = effective_remark(v, f["end_date"].value if "end_date" in f else "")
    return v


recs = []
for wk in workers:
    f = rows.get(wk.id, {})
    rec = {"id": wk.id}
    for k, *_ in FIELDS:
        rec[k] = mask_aadhaar(value(f, k)) if k == "aadhaar_no" else value(f, k)
    rec["incomplete"] = any(FIELD_BY_KEY[k]["required"] and not value(f, k) for k, *_ in FIELDS)
    rec["unconfirmed"] = sum(1 for v in f.values() if v.status == "needs_confirmation")
    recs.append(rec)
df = pd.DataFrame(recs)
c1, c2 = st.columns([3, 2])
q = c1.text_input("Search (name, mobile, designation, company)")
rem = c2.multiselect("Remark", REMARKS, placeholder="All remarks")
c3, c4 = st.columns(2)
inc = c3.checkbox("Only incomplete records")
unc = c4.checkbox("Only records with unconfirmed fields")
if q:
    df = df[df.apply(lambda r: q.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
if inc:
    df = df[df.incomplete]
if unc:
    df = df[df.unconfirmed > 0]
if rem:
    df = df[df.remark.isin(rem)]
st.caption(f"{len(df)} of {len(recs)} workers")
first = ["id", "name", "company", "remark", "designation", "mobile", "start_date", "end_date"]
st.dataframe(df[first + [c for c in df.columns if c not in first]], width="stretch", hide_index=True,
             column_config={"id": "No.", "incomplete": "Incomplete", "unconfirmed": "Unconfirmed",
                            **{k: c["label"] for k, c in FIELD_BY_KEY.items()}})   # real labels, not field keys

admin = st.session_state.get("user", {}).get("role") == "admin"
reveal = admin and st.checkbox("Show full Aadhaar numbers and documents (also in the export)")
if not admin:
    st.caption("Only admins can see full Aadhaar numbers and documents.")
export = []
for _, r in df.iterrows():
    f = rows.get(r["id"], {})
    export.append({"id": r["id"], **{k: value(f, k) for k, *_ in FIELDS}})
ex = pd.DataFrame(export)
if not reveal and "aadhaar_no" in ex:
    ex["aadhaar_no"] = ex["aadhaar_no"].map(mask_aadhaar)
st.download_button("Export CSV", ex.to_csv(index=False).encode(), "workers.csv", "text/csv", width="stretch")

st.divider()
pick = st.selectbox("Worker details", df["id"].tolist(), format_func=lambda i: f"#{i} {df[df.id == i].name.iloc[0]}") if len(df) else None
if pick:
    f = rows.get(pick, {})
    docs = [d for d in s.query(Document).filter_by(worker_id=pick).all() if Path(d.path).exists()]
    photo = next((d.path for d in docs if d.type == "photo_final"), None)
    head_photo, head_text = st.columns([1, 3], vertical_alignment="center") if photo else (None, st.container())
    if photo:
        head_photo.image(photo, width=110)
    with head_text:
        st.subheader(value(f, "name") or f"Worker #{pick}")
        st.caption(" · ".join(x for x in (value(f, "company"), value(f, "designation"), value(f, "remark")) if x))
    st.download_button("Print (download PDF)",
                       build_pdf({k: value(f, k) for k, *_ in FIELDS}, {k: c["label"] for k, c in FIELD_BY_KEY.items()},
                                 photo, pick, mask=None if reveal else mask_aadhaar),
                       f"worker_{pick}.pdf", "application/pdf", type="primary", width="stretch")
    with st.expander("Edit salary, PF and ESIC numbers"):
        new = {"current_salary": st.text_input("Current salary", value=value(f, "current_salary"), key=f"edsal_{pick}"),
               "pf_no": st.text_input("PF number", value=value(f, "pf_no"), key=f"edpf_{pick}"),
               "esic_no": st.text_input("ESIC number", value=value(f, "esic_no"), key=f"edesic_{pick}")}
        if st.button("Save changes", key=f"edsave_{pick}", width="stretch"):
            if new["current_salary"].strip() and parse_amount(new["current_salary"]) is None:
                st.error("Enter the salary as a number.")
            else:
                save_field_values(s, pick, new)
                st.session_state.flash = f"Saved changes for worker #{pick}."
                st.rerun()
    for title, _hindi, keys in SECTIONS:   # the same four groups as the printed PDF
        cells = []
        for k in keys:
            v = value(f, k)
            if k == "aadhaar_no" and not reveal:
                v = mask_aadhaar(v)
            label, text = html.escape(FIELD_BY_KEY[k]["label"]), html.escape(v or "") or "&ndash;"   # typed text is escaped
            cells.append(f'<div class="kv{" wide" if k in FULL_WIDTH else ""}"><span class="k">{label}</span>'
                         f'<span class="v{"" if v else " e"}">{text} {chip(f[k].status) if k in f and v else ""}</span></div>')
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown('<div class="kvgrid">' + "".join(cells) + "</div>", unsafe_allow_html=True)
    if reveal:   # the document images show the full Aadhaar number, so they follow the same rule
        with st.expander("Documents"):
            for d in docs:
                if d.type != "photo_final":
                    st.image(d.path, caption=d.type)
s.close()
