"""New worker page: upload slots or a sample set, read them, then go straight to Review."""
import shutil
import streamlit as st
from core import pipeline, samples
from core.config import SLOTS, load_companies
from core.ui import temp_dir, clear_temp

st.title("New worker")
st.caption("Add whatever documents the worker brought; every one is optional. "
           "The app reads them and you check the result before saving.")
if st.session_state.get("batch"):
    st.info("A record is waiting to be checked. Reading new documents replaces it.")
    st.page_link("views/review.py", label="Continue checking it")

companies = load_companies()   # edit config/companies.json
if companies:
    st.subheader("1. Choose the company")
company = st.selectbox("Company", [""] + companies, format_func=lambda c: c or "Select company", key="up_company",
                       help="The company this worker is supplied to. Choose it first, then add the documents.") if companies else ""

st.subheader("2. Add the documents" if companies else "Add the documents")
LABELS = {"form": "BIO-DATA form (handwritten)", "aadhaar": "Aadhaar (front and back)",
          "pan": "PAN card", "bank": "Cheque or passbook", "photo": "Worker photo"}
uploads = {}
with st.container(border=True):
    for i, slot in enumerate(SLOTS):
        if i % 2 == 0:
            row = st.columns(2)   # one row per pair, so a phone keeps the same order when they stack
        uploads[slot] = row[i % 2].file_uploader(LABELS[slot], type=["jpg", "jpeg", "png", "webp"],
                                                 accept_multiple_files=True, key=f"up_{slot}")
read = st.button("Read documents", type="primary", width="stretch")

with st.expander("Try it with sample documents"):
    sets = samples.list_sets()
    choice = st.selectbox("Sample set", sets, format_func=lambda p: p.name, disabled=not sets,
                          help="Synthetic demo_data, plus anything you put in ./sample_data.")
    if not sets:
        st.info("No sample sets found. Put images in sample_data/<name>/ named form*, aadhaar*, pan*, bank*, photo*.")
    load = st.button("Read sample", disabled=not sets, width="stretch")


def stage_sample(paths_by_slot):
    """Copy files into the temp folder so deleting temp never touches the originals."""
    d = temp_dir()
    out = {s: [] for s in SLOTS}
    for s, ps in paths_by_slot.items():
        for i, p in enumerate(ps):
            dst = d / f"{s}_{i + 1}{p.suffix.lower()}"
            shutil.copy(p, dst)
            out[s].append(dst)
    return out


def stage_uploads():
    d = temp_dir()
    out = {s: [] for s in SLOTS}
    for s, files in uploads.items():
        for i, f in enumerate(files):
            p = d / f"{s}_{i + 1}{'.' + f.name.rsplit('.', 1)[-1].lower() if '.' in f.name else '.jpg'}"
            p.write_bytes(f.getbuffer())
            out[s].append(p)
    return out


if read and not any(uploads.values()):
    st.warning("Add at least one document first. To type everything by hand, open Review and start a blank record.")
elif (read or (load and choice)) and companies and not company:
    st.warning("Choose the company first.")
elif read or (load and choice):
    clear_temp()   # nothing from the previous worker (values, photo, images) may carry over
    paths = stage_uploads() if read else stage_sample(samples.load_set(choice))
    bar = st.progress(0.0, text="Starting")
    res = pipeline.process(paths, progress=lambda f, t: bar.progress(min(f, 1.0), text=t))
    res["paths"] = paths
    if company:
        res["edits"] = {"company": company}   # Review starts with the company already chosen
    st.session_state.batch = res
    st.switch_page("views/review.py")
