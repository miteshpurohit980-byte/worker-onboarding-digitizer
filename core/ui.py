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
    for k in list(st.session_state):   # per-worker state must never reach the next worker
        if k.startswith(("in_", "learn_")) or k in ("batch", "same_addr", "use_camera", "photo_override"):
            del st.session_state[k]


def bgr_to_rgb(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if img is not None and img.ndim == 3 else img


def mask_aadhaar(v):
    d = "".join(c for c in (v or "") if c.isdigit())
    return "XXXX XXXX " + d[-4:] if len(d) >= 4 else v


MOBILE_CSS = """
<style>
/* Mobile first. Colours come from the Streamlit theme, so this works in light and dark mode. */
#MainMenu, [data-testid="stToolbar"] { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; height: 0; pointer-events: none; z-index: 1; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
.block-container { max-width: 760px; padding: 5rem 1rem 3rem 1rem; }
h1 { font-size: 1.6rem !important; font-weight: 700 !important; letter-spacing: -0.01em; margin-bottom: 0.25rem; }
h2, h3 { font-weight: 650 !important; margin-top: 1.25rem !important; }
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  min-height: 3rem; font-size: 1rem; border-radius: 12px; font-weight: 600; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] { font-size: 16px; min-height: 2.75rem; }
.stCheckbox label, .stToggle label { padding: 0.35rem 0; font-size: 1rem; }
[data-testid="stFileUploaderDropzone"] { padding: 1rem; border-radius: 12px; }
[data-testid="stForm"], [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }

/* Navigation bar: fixed at the top on every screen size. */
.st-key-navbar { position: fixed; left: 0; right: 0; top: 0; z-index: 1000; padding: calc(0.35rem + env(safe-area-inset-top)) 0.5rem 0.35rem;
  background: var(--background-color, #fff); border-bottom: 1px solid rgba(128,128,128,0.25); box-shadow: 0 2px 12px rgba(0,0,0,0.05); }
.st-key-navbar [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 0.25rem !important; max-width: 760px; margin: 0 auto; }
.st-key-navbar [data-testid="stColumn"] { min-width: 0 !important; flex: 1 1 0 !important; }
.st-key-navbar [data-testid="stElementContainer"], .st-key-navbar [data-testid="stPageLink"], .st-key-navbar [data-testid="stPageLink"] > div, .st-key-navbar a { width: 100% !important; }
.st-key-navbar a { display: flex; justify-content: center; align-items: center; min-height: 3rem; padding: 0 0.25rem;
  border-radius: 12px; text-decoration: none; font-size: 0.9rem; font-weight: 600; color: inherit; opacity: 0.65; }
.st-key-navbar a p { font-size: 0.9rem; font-weight: 600; margin: 0; }
.st-key-navbar a[aria-current="page"] { background: rgba(138,40,50,0.14); opacity: 1; }
.st-key-navbar a[aria-current="page"] p { color: #8a2832; font-weight: 700; }
@media (prefers-color-scheme: dark) { .st-key-navbar a[aria-current="page"] p { color: #f0a8b0; } }
.st-key-whoami { margin-bottom: 0.5rem; }
.st-key-whoami [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; align-items: center; }
.st-key-whoami [data-testid="stColumn"]:first-child { flex: 1 1 auto !important; min-width: 0 !important; }
.st-key-whoami [data-testid="stColumn"]:last-child { flex: 0 0 7rem !important; min-width: 7rem !important; }
.st-key-whoami .stButton > button { min-height: 2.25rem; font-size: 0.85rem; }

/* Attendance table: one row per worker. It keeps its columns on a phone and scrolls sideways instead of stacking. */
.st-key-atttable { overflow-x: auto; padding-bottom: 0.5rem; }
.st-key-atttable [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; min-width: 680px; gap: 0.4rem !important; }
.st-key-atttable [data-testid="stColumn"] { min-width: 0 !important; }
[class*="st-key-attin_"] button { background: #1b7f3b; border-color: #1b7f3b; }
[class*="st-key-attout_"] button { background: #c53030; border-color: #c53030; }
[class*="st-key-attin_"] button:hover { background: #166a31; border-color: #166a31; }
[class*="st-key-attout_"] button:hover { background: #a82727; border-color: #a82727; }
[class*="st-key-attin_"] button p, [class*="st-key-attout_"] button p { color: #fff; }

/* Login: a centred card about 400px wide. */
.st-key-logincard { max-width: 400px; margin: 3vh auto 0 auto; }
.st-key-logincard [data-testid="stForm"] { padding: 1.25rem; box-shadow: 0 4px 20px rgba(0,0,0,0.06); }
.st-key-logincard h1, .st-key-logincard [data-testid="stCaptionContainer"] { text-align: center; }

@media (max-width: 640px) {
  .block-container { padding: 4.75rem 0.8rem 3rem 0.8rem; }
  h1 { font-size: 1.45rem !important; }
  [data-testid="stHorizontalBlock"] { gap: 0.4rem; }
  /* Six tabs do not fit in one row on a phone: keep full labels and let the bar scroll sideways. */
  .st-key-navbar [data-testid="stHorizontalBlock"] { overflow-x: auto; scrollbar-width: none; }
  .st-key-navbar [data-testid="stColumn"] { flex: 1 0 4.8rem !important; min-width: 4.8rem !important; }
  .st-key-navbar a, .st-key-navbar a p { font-size: 0.78rem; }
}
</style>
"""


def inject_css():
    st.markdown(MOBILE_CSS, unsafe_allow_html=True)
