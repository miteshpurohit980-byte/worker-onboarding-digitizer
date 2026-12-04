"""Admin only: engine info, reset, dictionaries."""
import streamlit as st
from core import ocr, recognizers
from core.config import load_dictionaries
from core.ui import clear_temp

user = st.session_state.get("user")
if not user or user["role"] != "admin":
    st.error("This page is for admins.")
    st.stop()

st.title("Admin")
st.subheader("Engines on this machine")
st.write("Printed text:", ocr.engine() or "none (manual entry only)")
r = recognizers.get()
st.write("Handwriting:", r.name if r else "none (crops only, type values)")
st.divider()
st.subheader("Reset")
st.caption("Deletes the temporary images and the record you are working on. Saved workers are not touched.")
if st.button("Start over (delete temp files)", width="stretch"):
    clear_temp()
    st.success("Temporary files deleted.")
st.divider()
st.subheader("Dictionaries")
st.caption("Values the app snaps handwriting to. New values are added from the Review page.")
for name, vals in load_dictionaries().items():
    with st.expander(f"{name} ({len(vals)})"):
        st.write(", ".join(vals))
