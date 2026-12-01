"""New worker page: upload slots, load sample, process."""
import shutil
import streamlit as st
from core import pipeline, samples
from core.config import SLOTS
from core.ui import temp_dir

st.title("Worker Onboarding Digitizer")
st.caption("Proof of concept. Upload a worker's documents, the app reads them, you check and save. "
           "A person always confirms the result: the goal is less typing, not zero people.")

LABELS = {"form": "Handwritten BIO-DATA form", "aadhaar": "Aadhaar (front/back, several images ok)",
          "pan": "PAN card", "bank": "Cheque / passbook", "photo": "Worker photo"}
uploads = {}
for slot in SLOTS:
    uploads[slot] = st.file_uploader(LABELS[slot], type=["jpg", "jpeg", "png", "webp"],
                                     accept_multiple_files=True, key=f"up_{slot}")

st.markdown("---")
sets = samples.list_sets()
choice = st.selectbox("Sample sets (synthetic demo_data, plus your own ./sample_data)", sets, format_func=lambda p: p.name,
                      disabled=not sets, help="Loads the images in that folder so the demo runs without uploading.")
if not sets:
    st.info("No sample sets found. Put images in sample_data/<name>/ named form*, aadhaar*, pan*, bank*, photo*.")
load = st.button("Load sample", disabled=not sets, width="stretch")


def stage(paths_by_slot):
    """Copy files into the temp folder so deleting temp never touches the originals."""
    d = temp_dir()
    out = {s: [] for s in SLOTS}
    for s, ps in paths_by_slot.items():
        for i, p in enumerate(ps):
            dst = d / f"{s}_{i + 1}{p.suffix.lower()}"
            shutil.copy(p, dst)
            out[s].append(dst)
    return out


paths = None
if load and choice:
    paths = stage(samples.load_set(choice))
elif st.button("Process", type="primary", width="stretch"):
    d = temp_dir()
    paths = {s: [] for s in SLOTS}
    for s, files in uploads.items():
        for i, f in enumerate(files):
            p = d / f"{s}_{i + 1}{'.' + f.name.rsplit('.', 1)[-1].lower() if '.' in f.name else '.jpg'}"
            p.write_bytes(f.getbuffer())
            paths[s].append(p)

if paths is not None:
    if not any(paths.values()):
        st.warning("Nothing to process. Upload at least one document, or type everything on the next page.")
    bar = st.progress(0.0, text="Starting")
    res = pipeline.process(paths, progress=lambda f, t: bar.progress(min(f, 1.0), text=t))
    res["paths"] = paths
    st.session_state.batch = res
    bar.empty()
    for w in res["warnings"]:
        st.warning(w)
    found = sum(1 for v in res["fields"].values() if v["value"])
    st.success(f"Read {found} fields. Open the Review page to check and save.")
    st.page_link("views/review.py", label="Go to Review", icon="➡️")
