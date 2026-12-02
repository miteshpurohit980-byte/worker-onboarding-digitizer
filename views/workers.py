"""Worker list: search, filters, CSV export, detail view."""
import pandas as pd
import streamlit as st
from pathlib import Path
from core.db import session, Worker, FieldValue, Document
from core.config import FIELDS, FIELD_BY_KEY
from core.ui import chip, mask_aadhaar
from core.employment import effective_remark
from core.pdf import build_pdf
from core.config import REMARKS

st.title("Workers")
s = session()
rows = {}
for fv in s.query(FieldValue).all():
    rows.setdefault(fv.worker_id, {})[fv.field] = fv
workers = s.query(Worker).order_by(Worker.id.desc()).all()
if not workers:
    st.info("No saved workers yet.")
    st.stop()

def value(f, k):
    v = f[k].value if k in f else ""
    if k == "remark":    # Left is automatic once the end date is reached
        v = effective_remark(v, f["end_date"].value if "end_date" in f else "")
    return v


recs = []
for w in workers:
    f = rows.get(w.id, {})
    rec = {"id": w.id}
    for k, *_ in FIELDS:
        rec[k] = mask_aadhaar(value(f, k)) if k == "aadhaar_no" else value(f, k)
    rec["incomplete"] = any(FIELD_BY_KEY[k]["required"] and not value(f, k) for k, *_ in FIELDS)
    rec["unconfirmed"] = sum(1 for v in f.values() if v.status == "needs_confirmation")
    recs.append(rec)
df = pd.DataFrame(recs)
q = st.text_input("Search (name, mobile, designation, company)")
c1, c2 = st.columns(2)
inc = c1.checkbox("Only incomplete records")
unc = c2.checkbox("Only records with unconfirmed fields")
rem = st.multiselect("Remark", REMARKS, placeholder="All remarks")
if q:
    df = df[df.apply(lambda r: q.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
if inc:
    df = df[df.incomplete]
if unc:
    df = df[df.unconfirmed > 0]
if rem:
    df = df[df.remark.isin(rem)]
first = ["id", "name", "company", "remark", "designation", "mobile", "start_date", "end_date"]
st.dataframe(df[first + [c for c in df.columns if c not in first]], width="stretch", hide_index=True)

reveal = st.checkbox("Reveal full Aadhaar numbers (in export and detail)")
export = []
for _, r in df.iterrows():
    f = rows.get(r["id"], {})
    export.append({"id": r["id"], **{k: value(f, k) for k, *_ in FIELDS}})
ex = pd.DataFrame(export)
if not reveal and "aadhaar_no" in ex:
    ex["aadhaar_no"] = ex["aadhaar_no"].map(mask_aadhaar)
st.download_button("Export CSV", ex.to_csv(index=False).encode(), "workers.csv", "text/csv")

st.markdown("---")
pick = st.selectbox("Detail view", df["id"].tolist(), format_func=lambda i: f"#{i} {df[df.id == i].name.iloc[0]}") if len(df) else None
if pick:
    f = rows.get(pick, {})
    left, right = st.columns([2, 1])
    with left:
        for k, *_ in FIELDS:
            v = value(f, k)
            if k == "aadhaar_no" and not reveal:
                v = mask_aadhaar(v)
            st.markdown(f"**{FIELD_BY_KEY[k]['label']}:** {v or '-'} " + (chip(f[k].status) if k in f else ""), unsafe_allow_html=True)
    docs = s.query(Document).filter_by(worker_id=pick).all()
    photo = next((d.path for d in docs if d.type == "photo_final"), None)
    pdf_vals = {k: value(f, k) for k, *_ in FIELDS}
    st.download_button("Print (download PDF)", build_pdf(pdf_vals, {k: FIELD_BY_KEY[k]["label"] for k in FIELD_BY_KEY},
                                                           photo, pick, mask=None if reveal else mask_aadhaar),
                       f"worker_{pick}.pdf", "application/pdf", type="primary", width="stretch")
    with right:
        for d in docs:
            if Path(d.path).exists():
                st.image(d.path, caption=d.type)
s.close()
