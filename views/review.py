"""Review/edit page: problem fields first, source image on tap, then photo, consent and Save."""
import shutil
import cv2
import numpy as np
import streamlit as st
from core import merge, postprocess, validators as V
from core.config import FIELDS, FIELD_BY_KEY, UPLOADS, REMARKS, MARITAL_OPTIONS, MANUAL_ONLY, add_to_dictionary, load_companies, load_dictionaries
from core.employment import end_reached, effective_remark
from core.db import session, Worker, Document, FieldValue, Correction
from core.ui import chip, badge, EXPLAIN, clear_temp, bgr_to_rgb
from core.photo import crop_face

LEARN = ("designation", "department", "education")
COMPANY_REQUIRED = bool(load_companies())   # every worker belongs to a company once the list is set up

st.title("Check and save")
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
b = st.session_state.get("batch")
if not b:
    st.info("Nothing to check yet. Upload a worker's documents, or type a record by hand.")
    st.page_link("views/app_page.py", label="Upload documents")
    if st.button("Start blank record", width="stretch"):
        clear_temp()
        st.session_state.batch = {"fields": merge.merge([]), "candidates": [], "warnings": [], "crops": {},
                                  "photo": None, "images": {}, "paths": {}}
        st.rerun()
    st.stop()

fields = b["fields"]
edits = b.setdefault("edits", {})   # survives switching pages; widget state alone does not
for w in b["warnings"]:
    st.warning(w)

for key, *_ in FIELDS:
    if f"in_{key}" not in st.session_state:
        st.session_state[f"in_{key}"] = edits.get(key, fields[key]["value"] or ("Working" if key == "remark" else ""))
if end_reached(st.session_state["in_end_date"]):
    st.session_state["in_remark"] = "Left"   # End date reached: the remark is Left automatically
perm = st.session_state["in_permanent_address"].strip()
if "same_addr" not in st.session_state:
    st.session_state.same_addr = edits.get("_same_addr", bool(perm) and perm == (fields["temp_address"]["value"] or "").strip())
same_addr = st.session_state.same_addr
if same_addr:
    st.session_state["in_temp_address"] = perm   # shown greyed out, copied from permanent


def has_source(key):
    f = fields[key]
    return (f["source"] == "form" and b["crops"].get(key) is not None) or bool(f["source_document"])


def show_source(key):
    f = fields[key]
    crop = b["crops"].get(key)
    if f["source"] == "form" and crop is not None:
        st.image(bgr_to_rgb(crop["raw"]), caption="Handwritten line")
        return
    slot = {"aadhaar": "aadhaar", "aadhaar_back": "aadhaar", "pan": "pan", "cheque": "bank", "form": "form"}.get(f["source"])
    imgs = b["images"].get(slot, [])
    if imgs:
        idx = 0
        if "#" in (f["source_document"] or ""):
            idx = min(int(f["source_document"].split("#")[1]) - 1, len(imgs) - 1)
        st.image(bgr_to_rgb(imgs[idx]), caption=f["source_document"])


def status_of(key):
    f, val = fields[key], st.session_state[f"in_{key}"]
    if key == "temp_address" and same_addr:
        return "manual" if val else "missing"
    if val.strip() != (f["value"] or "").strip():
        return "manual" if val.strip() else "missing"
    return f["status"]


def render(key):
    cfg, f = FIELD_BY_KEY[key], fields[key]
    same = key == "temp_address" and same_addr
    with st.container(border=True):
        if key == "temp_address":
            st.toggle("Same as permanent address", key="same_addr")
        crop = b["crops"].get(key)
        if crop is not None and f["source"] in (None, "form") and not same:
            # the handwritten line right where you type, trimmed to the ink so it stays legible on a phone
            ink = crop.get("tight")
            st.image(bgr_to_rgb(ink if ink is not None else crop["raw"]), width="content")
        label = cfg["label"] + (" *" if cfg["required"] or (key == "company" and COMPANY_REQUIRED) else "")
        if key == "company":
            companies = load_companies()   # edit config/companies.json to change this list
            if companies:
                opts = [""] + companies + ([f["value"]] if f["value"] and f["value"] not in companies else [])
                if st.session_state["in_company"] not in opts:
                    opts.append(st.session_state["in_company"])
                val = st.selectbox(label, opts, format_func=lambda x: x or "Select company", key="in_company")
            else:
                st.selectbox(label, ["Company list coming soon"], disabled=True)
                val = st.session_state["in_company"]
        elif key == "marital_status":
            opts = [""] + MARITAL_OPTIONS          # fixed list, no free text
            if st.session_state["in_marital_status"] not in opts:
                st.session_state["in_marital_status"] = ""     # unmapped OCR guess: admin picks from the dropdown
            val = st.selectbox(label, opts, format_func=lambda x: x or "Select marital status", key="in_marital_status")
        elif key == "remark":
            left = end_reached(st.session_state["in_end_date"])
            val = st.selectbox(label, REMARKS, key="in_remark", disabled=left)
            if left:
                st.caption("The end date has been reached, so the remark is Left.")
        elif cfg["type"] == "date":
            val = st.text_input(label, key=f"in_{key}", placeholder="DD/MM/YYYY")
        else:
            val = st.text_input(label, key=f"in_{key}", disabled=same)
        status = status_of(key)
        source = badge(f["source"]) if f["source"] and status != "manual" else ""
        st.markdown(chip(status) + " " + source, unsafe_allow_html=True)
        for n in f["notes"]:
            st.caption(("Problem: " if "invalid" in n else "Check: ") + n)
        if has_source(key) and f["source"] != "form":
            with st.popover("View source", width="stretch"):
                show_source(key)
        if key in LEARN and val.strip() and val.strip().lower() not in [x.lower() for x in load_dictionaries()[key]]:
            st.checkbox(f"Remember '{val.strip()}' as a {cfg['label'].lower()} for next time", key=f"learn_{key}",
                        help="Adds it to the list the app matches handwriting against.")


# Grouping uses what was extracted, not what is typed, so a field never jumps while you edit it.
order = [k for k, *_ in FIELDS if k not in MANUAL_ONLY]
order.remove("temp_address")
order.insert(order.index("permanent_address") + 1, "temp_address")
fix, check, rest = [], [], []
for key in order:
    f = fields[key]
    if f["notes"] or (not f["value"] and FIELD_BY_KEY[key]["required"]):
        fix.append(key)
    elif f["status"] == "needs_confirmation":
        check.append(key)
    else:
        rest.append(key)

required = [k for k, *_ in FIELDS if FIELD_BY_KEY[k]["required"] or (k == "company" and COMPANY_REQUIRED)]
filled = sum(1 for k in required if st.session_state[f"in_{k}"].strip())
st.progress(filled / len(required), text=f"{filled} of {len(required)} required fields filled")
with st.expander("What do the coloured labels mean?"):
    for s, t in EXPLAIN.items():
        st.markdown(chip(s) + " " + t, unsafe_allow_html=True)

if fix:
    st.subheader(f"Needs your attention ({len(fix)})")
    for key in fix:
        render(key)
if check:
    st.subheader(f"Check what was read ({len(check)})")
    for key in check:
        render(key)
if rest:
    with st.expander(f"Verified and optional fields ({len(rest)})"):
        for key in rest:
            render(key)

st.subheader("PF and ESIC numbers")
st.caption("Type these if the worker has them. They are not on any document.")
for key in MANUAL_ONLY:
    render(key)

values = {k: st.session_state[f"in_{k}"] for k, *_ in FIELDS}
edits.update(values)
edits["_same_addr"] = same_addr
age = postprocess.age_warning(values["dob"])
if age:
    st.error(age)

st.subheader("Photo")
preview = st.container()
# The camera is only switched on when asked, so opening this page never prompts for it.
cam = st.camera_input("Take photo", key="cam") if st.toggle("Take a live photo", key="use_camera") else None
up = st.file_uploader("Or upload a photo", type=["jpg", "jpeg", "png"], key="photo_up")
new = cam or up
if new is not None:
    im = cv2.imdecode(np.frombuffer(new.getvalue(), np.uint8), cv2.IMREAD_COLOR)
    if im is not None:
        c, msg = crop_face(im, min_blur=0)
        st.session_state.photo_override = {"image": c if c is not None else im,
                                           "label": "live capture" if cam else "uploaded photo"}
        if c is None:
            st.caption(f"Face crop failed ({msg}), keeping the full image.")
ph = st.session_state.get("photo_override") or b.get("photo")
with preview:
    if ph is not None:
        st.image(bgr_to_rgb(ph["image"]), width=200, caption=ph["label"])
    else:
        st.info("No usable face found. Take a photo or upload one.")

st.subheader("Save")
consent = st.checkbox("Worker has given permission to store their data for employment purposes")

# recompute statuses for what will be saved
final = {}
for key, *_ in FIELDS:
    f = fields[key]
    v = values[key].strip()
    if v != (f["value"] or "").strip():
        final[key] = {"value": v, "source": "manual" if v else None, "status": "manual" if v else "missing", "confidence": 0.0}
    else:
        final[key] = {"value": v, "source": f["source"], "status": f["status"], "confidence": f["confidence"]}
if same_addr:
    pa = final["permanent_address"]
    final["temp_address"] = {"value": pa["value"], "source": "same as permanent", "status": pa["status"], "confidence": pa["confidence"]}
for k in ("start_date", "end_date"):   # store dates as DD/MM/YYYY
    ok, norm = V.parse_date(final[k]["value"])
    if final[k]["value"] and ok:
        final[k]["value"] = norm
final["remark"]["value"] = effective_remark(final["remark"]["value"], final["end_date"]["value"])
bad_dates = [FIELD_BY_KEY[k]["label"] for k in ("start_date", "end_date")
             if final[k]["value"] and not V.parse_date(final[k]["value"])[0]]
missing = [FIELD_BY_KEY[k]["label"] for k, v in final.items()
           if (FIELD_BY_KEY[k]["required"] or (k == "company" and COMPANY_REQUIRED)) and not v["value"]]
unconfirmed = [k for k, v in final.items() if v["status"] == "needs_confirmation"]

number = final["aadhaar_no"]["value"]
if number:
    s = session()
    dup = s.query(FieldValue.worker_id).filter_by(field="aadhaar_no", value=number).first()
    s.close()
    if dup:
        st.warning(f"This Aadhaar number is already saved as worker #{dup[0]}. Saving creates a second record.")
if bad_dates:
    st.error("Use DD/MM/YYYY for: " + ", ".join(bad_dates))
if missing:
    st.error("Required fields still empty: " + ", ".join(missing))
elif not consent:
    st.caption("Tick the permission box to enable Save.")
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
        if key in LEARN and v["value"] and st.session_state.get(f"learn_{key}"):
            add_to_dictionary(key, v["value"])
    worker_id = w.id
    s.commit()
    s.close()
    clear_temp()
    st.session_state.flash = f"Saved as worker #{worker_id}. Temporary images were deleted."
    st.rerun()

if st.button("Discard this record", width="stretch"):
    clear_temp()
    st.rerun()
