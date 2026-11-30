"""Review/edit page: chips and source badges on the left, source image on the right."""
import shutil
import cv2
import numpy as np
import streamlit as st
from datetime import datetime
from core import merge, postprocess, validators as V
from core.config import FIELDS, FIELD_BY_KEY, UPLOADS, add_to_dictionary
from core.db import session, Worker, Document, FieldValue, Correction
from core.ui import chip, badge, EXPLAIN, clear_temp, bgr_to_rgb
from core.photo import crop_face

st.set_page_config(page_title="Review", layout="wide")
st.title("Review and save")
b = st.session_state.get("batch")
if not b:
    st.info("Nothing to review yet. Go to the New worker page first, or start a blank record below.")
    if st.button("Start blank record"):
        st.session_state.batch = {"fields": merge.merge([]), "candidates": [], "warnings": [], "crops": {},
                                  "photo": None, "images": {}, "paths": {}}
        st.rerun()
    st.stop()

fields = b["fields"]
left, right = st.columns([1, 1])
if "manual" not in st.session_state:
    st.session_state.manual = {}

with left:
    st.markdown("**Status chips:** " + " ".join(chip(s) for s in ("verified", "needs_confirmation", "manual", "missing")))
    with st.expander("What do the chips mean?"):
        for s, t in EXPLAIN.items():
            st.write(f"**{s}**: {t}")
    selected = st.session_state.get("selected", FIELDS[0][0])
    values = {}
    for key, *_ in FIELDS:
        cfg, f = FIELD_BY_KEY[key], fields[key]
        c1, c2 = st.columns([3, 2])
        with c1:
            kw = f"in_{key}"
            val = st.text_input(cfg["label"] + (" *" if cfg["required"] else ""), value=f["value"] or "", key=kw)
            values[key] = val
            if val != (f["value"] or ""):
                status = "manual" if val.strip() else "missing"
            else:
                status = f["status"]
        with c2:
            st.write("")
            st.markdown(chip(status) + " " + (badge(f["source"]) if f["source"] and status != "manual" else ""), unsafe_allow_html=True)
            if st.button("show source", key=f"sel_{key}"):
                st.session_state.selected = key
                st.rerun()
        for n in f["notes"]:
            st.caption(("🔴 " if "invalid" in n or "Conflict" in n else "⚠️ ") + n)
        if status == "missing":
            st.caption("Upload the document or type it.")
    age = postprocess.age_warning(values.get("dob", ""))
    if age:
        st.error(age)

with right:
    key = st.session_state.get("selected", FIELDS[0][0])
    st.subheader(f"Source for: {FIELD_BY_KEY[key]['label']}")
    f = fields[key]
    crop = b["crops"].get(key)
    if f["source"] == "form" and crop is not None:
        st.image(bgr_to_rgb(crop["raw"]), caption="Handwritten line (zoom with the image's fullscreen button)")
    elif f["source_document"]:
        slot = {"aadhaar": "aadhaar", "aadhaar_back": "aadhaar", "pan": "pan", "cheque": "bank", "form": "form"}.get(f["source"])
        imgs = b["images"].get(slot, [])
        if imgs:
            idx = 0
            if "#" in (f["source_document"] or ""):
                idx = min(int(f["source_document"].split("#")[1]) - 1, len(imgs) - 1)
            st.image(bgr_to_rgb(imgs[idx]), caption=f"{f['source_document']}")
    else:
        st.info("No source image for this field. It is missing or typed by hand.")
    for a in f["alternatives"]:
        st.warning(f"Conflicting value from {a['source']}: {a['value']} (default kept: the higher priority source)")
    st.markdown("---")
    st.subheader("Photo")
    ph = st.session_state.get("photo_override") or b.get("photo")
    if ph is not None:
        st.image(bgr_to_rgb(ph["image"]), width=200, caption=ph["label"])
    else:
        st.info("No usable face found. Take a photo or upload one.")
    t1, t2 = st.tabs(["Live capture", "Upload photo"])
    with t1:
        cam = st.camera_input("Take photo", key="cam")
    with t2:
        up = st.file_uploader("Photo file", type=["jpg", "jpeg", "png"], key="photo_up")
    new = cam or up
    if new is not None:
        im = cv2.imdecode(np.frombuffer(new.getvalue(), np.uint8), cv2.IMREAD_COLOR)
        if im is not None:
            c, msg = crop_face(im, min_blur=0)
            st.session_state.photo_override = {"image": c if c is not None else im,
                                               "label": "live capture" if cam else "uploaded photo"}
            if c is None:
                st.caption(f"Face crop failed ({msg}), keeping the full image.")

st.markdown("---")
consent = st.checkbox("Worker has given permission to store their data for employment purposes")

# recompute statuses for what the admin sees and what will be saved
final = {}
for key, *_ in FIELDS:
    f = fields[key]
    v = values[key].strip()
    if v != (f["value"] or "").strip():
        final[key] = {"value": v, "source": "manual" if v else None, "status": "manual" if v else "missing", "confidence": 0.0}
    else:
        final[key] = {"value": v, "source": f["source"], "status": f["status"], "confidence": f["confidence"]}
missing = [FIELD_BY_KEY[k]["label"] for k, v in final.items() if FIELD_BY_KEY[k]["required"] and not v["value"]]
unconfirmed = [k for k, v in final.items() if v["status"] == "needs_confirmation"]
if missing:
    st.error("Required fields still empty: " + ", ".join(missing))
if unconfirmed:
    st.info(f"{len(unconfirmed)} field(s) are not confirmed. They can be saved but stay marked.")
if st.button("Save worker", type="primary", disabled=bool(missing) or not consent):
    s = session()
    w = Worker(consent=True)
    s.add(w)
    s.flush()
    folder = UPLOADS / str(w.id)
    folder.mkdir(parents=True, exist_ok=True)
    for slot, ps in b.get("paths", {}).items():
        for p in ps:
            if p.exists():
                dst = folder / p.name
                shutil.copy(p, dst)
                s.add(Document(worker_id=w.id, type=slot, path=str(dst)))
    ph = st.session_state.get("photo_override") or b.get("photo")
    if ph is not None:
        pp = folder / "photo_final.jpg"
        cv2.imwrite(str(pp), ph["image"])
        s.add(Document(worker_id=w.id, type="photo_final", path=str(pp)))
    for key, v in final.items():
        s.add(FieldValue(worker_id=w.id, field=key, value=v["value"], source=v["source"], status=v["status"], confidence=v["confidence"]))
        auto = fields[key]
        if auto["value"]:   # corrections log: no personal values, only whether it changed
            cands = [c for c in b["candidates"] if c["field"] == key and c["source"] == auto["source"]]
            engine = f"{auto['source']}/{cands[0]['via']}" if cands else auto["source"]
            s.add(Correction(field=key, source=engine, confidence=auto["confidence"],
                             was_changed=(v["value"].strip() != auto["value"].strip())))
        if key in ("designation", "department", "marital_status", "education") and v["value"] and v["status"] == "manual":
            if st.session_state.get(f"learn_{key}"):
                add_to_dictionary(key, v["value"])
    s.commit()
    s.close()
    clear_temp()
    st.session_state.pop("photo_override", None)
    for k in list(st.session_state):
        if k.startswith(("in_", "sel_")):
            del st.session_state[k]
    st.success("Saved. Temporary images were deleted. See the Workers page.")
    st.rerun()

with st.expander("Add a confirmed new value to the dictionaries (designation, department, marital status, education)"):
    for key in ("designation", "department", "marital_status", "education"):
        if values.get(key) and final[key]["status"] == "manual":
            st.checkbox(f"Add '{values[key]}' to the {key} list when saving", key=f"learn_{key}")
