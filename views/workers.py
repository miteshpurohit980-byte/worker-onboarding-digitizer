"""Worker list: search, filters, CSV export, detail view. Full Aadhaar and documents are admin only."""
import pandas as pd
import streamlit as st
from pathlib import Path
from core.db import session, Worker, FieldValue, Document
from core.config import FIELDS, FIELD_BY_KEY
from core.ui import chip, mask_aadhaar

st.title("Workers")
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

recs = []
for w in workers:
    f = rows.get(w.id, {})
    get = lambda k: f[k].value if k in f else ""
    recs.append({"id": w.id, "name": get("name"), "mobile": get("mobile"), "designation": get("designation"),
                 "aadhaar": mask_aadhaar(get("aadhaar_no")), "incomplete": any(FIELD_BY_KEY[k]["required"] and not get(k) for k, *_ in FIELDS),
                 "unconfirmed": sum(1 for v in f.values() if v.status == "needs_confirmation")})
df = pd.DataFrame(recs)
q = st.text_input("Search (name, mobile, designation)")
c1, c2 = st.columns(2)
inc = c1.checkbox("Only incomplete records")
unc = c2.checkbox("Only records with unconfirmed fields")
if q:
    df = df[df.apply(lambda r: q.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
if inc:
    df = df[df.incomplete]
if unc:
    df = df[df.unconfirmed > 0]
st.caption(f"{len(df)} of {len(recs)} workers")
st.dataframe(df, width="stretch", hide_index=True,
             column_config={"id": "No.", "name": "Name", "mobile": "Mobile", "designation": "Designation",
                            "aadhaar": "Aadhaar", "incomplete": "Incomplete", "unconfirmed": "Unconfirmed"})

admin = st.session_state.get("user", {}).get("role") == "admin"
reveal = admin and st.checkbox("Show full Aadhaar numbers and documents (also in the export)")
if not admin:
    st.caption("Only admins can see full Aadhaar numbers and documents.")
export = []
for _, r in df.iterrows():
    f = rows.get(r["id"], {})
    export.append({"id": r["id"], **{k: (f[k].value if k in f else "") for k, *_ in FIELDS}})
ex = pd.DataFrame(export)
if not reveal and "aadhaar_no" in ex:
    ex["aadhaar_no"] = ex["aadhaar_no"].map(mask_aadhaar)
st.download_button("Export CSV", ex.to_csv(index=False).encode(), "workers.csv", "text/csv", width="stretch")

st.divider()
pick = st.selectbox("Worker details", df["id"].tolist(), format_func=lambda i: f"#{i} {df[df.id == i].name.iloc[0]}") if len(df) else None
if pick:
    f = rows.get(pick, {})
    docs = [d for d in s.query(Document).filter_by(worker_id=pick).all() if Path(d.path).exists()]
    for d in docs:
        if d.type == "photo_final":
            st.image(d.path, width=160)
    for k, *_ in FIELDS:
        if k in f:
            v = f[k].value
            if k == "aadhaar_no" and not reveal:
                v = mask_aadhaar(v)
            st.markdown(f"**{FIELD_BY_KEY[k]['label']}:** {v or '-'} {chip(f[k].status)}", unsafe_allow_html=True)
    if reveal:   # the document images show the full Aadhaar number, so they follow the same rule
        with st.expander("Documents"):
            for d in docs:
                if d.type != "photo_final":
                    st.image(d.path, caption=d.type)
s.close()
