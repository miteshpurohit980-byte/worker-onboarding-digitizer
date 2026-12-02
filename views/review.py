"""Review/edit page: chips and source badges on the left, source image on the right."""
import shutil
import cv2
import numpy as np
import streamlit as st
from datetime import datetime
from core import merge, postprocess, validators as V
from core.config import FIELDS, FIELD_BY_KEY, UPLOADS, REMARKS, add_to_dictionary, load_companies, load_dictionaries
from core.employment import end_reached, effective_remark
from core.db import session, Worker, Document, FieldValue, Correction
from core.ui import chip, badge, EXPLAIN, clear_temp, bgr_to_rgb
from core.photo import crop_face

st.title("Review and save")
b = st.session_state.get("batch")
if not b:
    st.info("Nothing to review yet. Go to the App page first, or start a blank record below.")
    if st.button("Start blank record"):
        st.session_state.batch = {"fields": merge.merge([]), "candidates": [], "warnings": [], "crops": {},
                                  "photo": None, "images": {}, "paths": {}}
        st.rerun()
    st.stop()


def show_source(key):
    f = fields[key]
    crop = b["crops"].get(key)
    if f["source"] == "form" and crop is not None:
        st.image(bgr_to_rgb(crop["raw"]), caption="Handwritten line (use the fullscreen button to zoom)")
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


fields = b["fields"]
left = st.container()      # one column: works on a phone and on a desktop
right = st.container()
if "manual" not in st.session_state:
    st.session_state.manual = {}

with left:
    st.markdown("**Status chips:** " + " ".join(chip(s) for s in ("verified", "needs_confirmation", "manual", "missing")))
    with st.expander("What do the chips mean?"):
        for s, t in EXPLAIN.items():
            st.write(f"**{s}**: {t}")
    values = {}
    LEARN = ("designation", "department", "marital_status", "education")
    order = [k for k, *_ in FIELDS]
    order.remove("temp_address")
    order.insert(order.index("permanent_address") + 1, "temp_address")   # permanent first, so temp can copy it
    for key in order:
        cfg, f = FIELD_BY_KEY[key], fields[key]
        same = False
        if key == "temp_address":
            perm = values.get("permanent_address", "").strip()
            default_same = bool(perm) and perm == (f["value"] or "").strip()
            same = st.toggle("Temporary address is the same as permanent address", value=default_same, key="same_addr")
            if same:
                st.session_state["in_temp_address"] = perm   # shown greyed out, copied from permanent
        kw = f"in_{key}"
        label = cfg["label"] + (" *" if cfg["required"] else "")
        if key == "company":
            companies = load_companies()
            if companies:
                opts = [""] + companies + ([f["value"]] if f["value"] and f["value"] not in companies else [])
                val = st.selectbox(label, opts, index=opts.index(f["value"]) if f["value"] in opts else 0,
                                   format_func=lambda x: x or "Select company", key=kw)
            else:
                st.selectbox(label, ["Company list coming soon"], disabled=True, key=kw)
                val = ""
        elif key == "remark":
            auto_left = end_reached(values.get("end_date", ""))
            if auto_left:
                st.session_state[kw] = "Left"
            elif kw not in st.session_state:
                st.session_state[kw] = f["value"] if f["value"] in REMARKS else "Working"
            val = st.selectbox(label, REMARKS, key=kw, disabled=auto_left)
            if auto_left:
                st.caption("The end date has been reached, so the remark is Left.")
        elif cfg["type"] == "date":
            val = st.text_input(label, value=f["value"] or "", key=kw, placeholder="DD/MM/YYYY")
        else:
            val = st.text_input(label, value=f["value"] or "", key=kw, disabled=same)
        values[key] = val
        if same:
            status = "manual"
        elif val != (f["value"] or ""):
            status = "manual" if val.strip() else "missing"
        else:
            status = f["status"]
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        with c1:
            st.markdown(chip(status) + " " + (badge(f["source"]) if f["source"] and status != "manual" else ""), unsafe_allow_html=True)
        with c2:
            if st.button("hide source" if st.session_state.get("selected") == key else "show source", key=f"sel_{key}", width="stretch"):
                st.session_state.selected = None if st.session_state.get("selected") == key else key
                st.rerun()
        if st.session_state.get("selected") == key:
            show_source(key)
        for n in f["notes"]:
            st.caption(("Problem: " if "invalid" in n or "Conflict" in n else "Check: ") + n)
        if status == "missing" and not same:
            st.caption("Upload the document or type it.")
        if key in LEARN and val.strip() and val.strip().lower() not in [x.lower() for x in load_dictionaries()[key]]:
            st.checkbox(f"Remember '{val.strip()}' as a {cfg['label'].lower()} for next time", key=f"learn_{key}",
                        help="Adds it to the list the app matches handwriting against, so the next worker with the same value matches without a warning.")
        st.markdown("&nbsp;", unsafe_allow_html=True)
    age = postprocess.age_warning(values.get("dob", ""))
    if age:
        st.error(age)

with right:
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
if st.session_state.get("same_addr"):
    pa = final["permanent_address"]
    final["temp_address"] = {"value": pa["value"], "source": "same as permanent", "status": pa["status"], "confidence": pa["confidence"]}
for k in ("start_date", "end_date"):   # store dates as DD/MM/YYYY
    ok, norm = V.parse_date(final[k]["value"])
    if final[k]["value"] and ok:
        final[k]["value"] = norm
final["remark"]["value"] = effective_remark(final["remark"]["value"], final["end_date"]["value"])
bad_dates = [FIELD_BY_KEY[k]["label"] for k in ("start_date", "end_date")
             if final[k]["value"] and not V.parse_date(final[k]["value"])[0]]
if bad_dates:
    st.error("Use DD/MM/YYYY for: " + ", ".join(bad_dates))
missing = [FIELD_BY_KEY[k]["label"] for k, v in final.items() if FIELD_BY_KEY[k]["required"] and not v["value"]]
unconfirmed = [k for k, v in final.items() if v["status"] == "needs_confirmation"]
if missing:
    st.error("Required fields still empty: " + ", ".join(missing))
if unconfirmed:
    st.info(f"{len(unconfirmed)} field(s) are not confirmed. They can be saved but stay marked.")
if st.button("Save worker", type="primary", disabled=bool(missing) or bool(bad_dates) or not consent, width="stretch"):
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
        if key in ("designation", "department", "marital_status", "education") and v["value"]:
            if st.session_state.get(f"learn_{key}"):
                add_to_dictionary(key, v["value"])
    s.commit()
    s.close()
    clear_temp()
    st.session_state.pop("photo_override", None)
    for k in list(st.session_state):
        if k.startswith(("in_", "sel_", "learn_")) or k == "same_addr":
            del st.session_state[k]
    st.success("Saved. Temporary images were deleted. See the Workers page.")
    st.rerun()
