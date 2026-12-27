# pages/4_Delivery_Performance.py
import streamlit as st
import plotly.express as px
from utils import load_enriched

st.title("🚚 Delivery Performance")
df = load_enriched()

c1, c2, c3, c4 = st.columns(4)
c1.metric("On-Time %", f"{(~df['is_late']).mean()*100:.1f}%")
c2.metric("Avg Delivery", f"{df['delivered_minutes'].mean():.1f} min")
c3.metric("Avg Promised", f"{df['promised_minutes'].mean():.1f} min")
c4.metric("Avg Δ (actual − promised)",
          f"{(df['delivered_minutes']-df['promised_minutes']).mean():.1f} min")

c1, c2 = st.columns(2)
with c1:
    st.subheader("Late Rate by City")
    lc = df.groupby("city")["is_late"].mean().reset_index()
    lc["is_late"] *= 100
    fig = px.bar(lc, x="city", y="is_late", color="city", text_auto=".1f")
    fig.update_layout(yaxis_title="Late %")
    st.plotly_chart(fig, use_container_width=True)
with c2:
    st.subheader("Late Rate by Hour")
    lh = df.groupby("hour")["is_late"].mean().reset_index()
    lh["is_late"] *= 100
    fig = px.bar(lh, x="hour", y="is_late", text_auto=".1f")
    fig.update_layout(yaxis_title="Late %")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Delivery Time Distribution by City")
fig = px.histogram(df, x="delivered_minutes", color="city", nbins=40)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Promised vs Delivered (sample)")
s = df.sample(min(3000, len(df)), random_state=42)
fig = px.scatter(s, x="promised_minutes", y="delivered_minutes",
                 color="is_late", opacity=0.4)
st.plotly_chart(fig, use_container_width=True)
