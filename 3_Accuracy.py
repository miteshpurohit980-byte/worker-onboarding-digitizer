"""Accuracy page: built only from the corrections log (no personal values stored)."""
import pandas as pd
import streamlit as st
from core.db import session, Correction

st.set_page_config(page_title="Accuracy", layout="wide")
st.title("Accuracy")
st.caption("How often the automatic value was accepted unchanged vs corrected, from the correction log.")
s = session()
df = pd.DataFrame([{"field": c.field, "source": c.source, "confidence": c.confidence, "changed": c.was_changed} for c in s.query(Correction).all()])
s.close()
if df.empty:
    st.info("No saved workers yet, so there is nothing to measure. Save a record on the Review page.")
    st.stop()


def table(by):
    g = df.groupby(by)["changed"].agg(total="count", corrected="sum").reset_index()
    g["accepted"] = g["total"] - g["corrected"]
    g["accepted_%"] = (100 * g["accepted"] / g["total"]).round(0)
    return g[[by, "total", "accepted", "corrected", "accepted_%"]]


st.subheader("Per field")
st.dataframe(table("field"), hide_index=True, use_container_width=True)
st.subheader("Per source / engine")
st.dataframe(table("source"), hide_index=True, use_container_width=True)
st.metric("Overall accepted unchanged", f"{100 * (1 - df.changed.mean()):.0f}%")
