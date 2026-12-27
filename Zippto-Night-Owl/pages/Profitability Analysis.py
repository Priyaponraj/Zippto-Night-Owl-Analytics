from utils import load_enriched, LAUNCH_DATE
import streamlit as st
_debug = load_enriched()
st.write("Total rows:", len(_debug))
st.write("Delivered count:", int(_debug["is_delivered"].sum()))
st.write("Post-launch count:", int(_debug["is_post_launch"].sum()))
st.write("created_at min/max:", _debug["created_at"].min(), "→", _debug["created_at"].max(), "| LAUNCH_DATE:", LAUNCH_DATE)
st.write("status values:", _debug["status"].value_counts(dropna=False).to_dict())
