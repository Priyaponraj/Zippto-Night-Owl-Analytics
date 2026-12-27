# pages/9_Refund_Analysis.py
import streamlit as st
import pandas as pd
import plotly.express as px
from utils import load_enriched

st.title("↩️ Refund Analysis")
df = load_enriched()
ref = df[df["is_refund"]]

c1, c2, c3 = st.columns(3)
c1.metric("Total Refunds", f"{len(ref):,}")
c2.metric("Refund Rate", f"{len(ref)/len(df)*100:.2f}%")
c3.metric("Refund GMV", f"₹{ref['gmv'].sum():,.0f}")

st.subheader("Refund Rate by Source System")
rs = df.groupby("source_system")["is_refund"].mean().reset_index()
rs["is_refund"] *= 100
fig = px.bar(rs, x="source_system", y="is_refund", text_auto=".2f")
fig.update_layout(yaxis_title="Refund %")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Refund Rate by Hour")
rh = df.groupby("hour")["is_refund"].mean().reset_index()
rh["is_refund"] *= 100
fig = px.bar(rh, x="hour", y="is_refund", text_auto=".2f")
fig.update_layout(yaxis_title="Refund %")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Refund Rate by Day of Week")
rd = df.groupby("day_of_week")["is_refund"].mean().reset_index()
rd["is_refund"] *= 100
order = ["Monday", "Tuesday", "Wednesday", "Thursday",
         "Friday", "Saturday", "Sunday"]
rd["day_of_week"] = pd.Categorical(rd["day_of_week"], categories=order, ordered=True)
rd = rd.sort_values("day_of_week")
fig = px.bar(rd, x="day_of_week", y="is_refund", text_auto=".2f")
fig.update_layout(yaxis_title="Refund %")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Refund vs Non-Refund: Delivery Time")
fig = px.box(df, x="is_refund", y="delivered_minutes")
st.plotly_chart(fig, use_container_width=True)
