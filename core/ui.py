"""Small helpers shared by the Streamlit pages."""
import shutil
import tempfile
from pathlib import Path
import cv2
import streamlit as st
import numpy as np

CHIP = {"verified": ("#1b7f3b", "verified"), "needs_confirmation": ("#b7791f", "needs confirmation"),
        "manual": ("#2b6cb0", "manual"), "missing": ("#c53030", "missing")}
EXPLAIN = {
    "verified": "A real check passed: valid checksum or format AND a second document agrees.",
    "needs_confirmation": "Read by OCR or handwriting recognition, or a check has not passed. Please confirm.",
    "manual": "Typed by the admin.",
    "missing": "Nothing found. Upload the document or type it.",
}


def chip(status):
    color, label = CHIP[status]
    return f'<span style="background:{color};color:white;padding:2px 8px;border-radius:10px;font-size:0.75rem">{label}</span>'


def badge(text):
    return f'<span style="background:#edf2f7;color:#2d3748;padding:2px 8px;border-radius:10px;font-size:0.75rem">{text}</span>'


def temp_dir():
    """One temp folder per in-progress record. Deleted on save or reset."""
    if "tmpdir" not in st.session_state:
        st.session_state.tmpdir = tempfile.mkdtemp(prefix="wod_")
    return Path(st.session_state.tmpdir)


def clear_temp():
    d = st.session_state.pop("tmpdir", None)
    if d:
        shutil.rmtree(d, ignore_errors=True)
    st.session_state.pop("batch", None)


def bgr_to_rgb(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if img is not None and img.ndim == 3 else img


def mask_aadhaar(v):
    d = "".join(c for c in (v or "") if c.isdigit())
    return "XXXX XXXX " + d[-4:] if len(d) >= 4 else v


MOBILE_CSS = """
<style>
/* Mobile first: roomy touch targets, no tiny text, less side padding on phones. Colours come from the
   Streamlit theme, so this works in light and dark mode. */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button { min-height: 3rem; font-size: 1rem; }
.stTextInput input, .stSelectbox div[data-baseweb="select"] { font-size: 16px; min-height: 2.75rem; }
.stCheckbox label, .stToggle label { padding: 0.35rem 0; font-size: 1rem; }
[data-testid="stFileUploaderDropzone"] { padding: 1rem; }
@media (max-width: 640px) {
  .block-container { padding: 1rem 0.8rem 4rem 0.8rem; }
  h1 { font-size: 1.6rem !important; }
  [data-testid="stHorizontalBlock"] { gap: 0.4rem; }
}
</style>
"""


def inject_css():
    st.markdown(MOBILE_CSS, unsafe_allow_html=True)
