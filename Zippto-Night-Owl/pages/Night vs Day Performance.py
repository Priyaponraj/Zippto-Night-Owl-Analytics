# pages/6_Night_vs_Day_Performance.py
import streamlit as st
import plotly.express as px
from utils import load_enriched, load_rider_cost

st.title("🌙 Night vs Day Performance")
st.caption("Night = 22:00–05:59 • Day = 06:00–21:59")

df = load_enriched()
df["period"] = df["hour"].apply(
    lambda h: "Night" if (h >= 22 or h <= 5) else "Day"
)

agg = (df.groupby("period")
         .agg(Orders=("order_id", "count"),
              Avg_GMV=("gmv", "mean"),
              Late_Rate=("is_late", "mean"),
              Avg_Delivery=("delivered_minutes", "mean"),
              Avg_Rider_Cost=("rider_cost_per_order", "mean"),
              Margin_Pct=("margin_pct", "mean"))
         .reset_index()
         .round(2))
agg["Late_Rate"] *= 100
st.dataframe(agg, use_container_width=True, hide_index=True)

c1, c2 = st.columns(2)
with c1:
    fig = px.bar(agg, x="period", y="Orders", color="period", text_auto=True)
    st.plotly_chart(fig, use_container_width=True)
with c2:
    fig = px.bar(agg, x="period", y="Late_Rate", color="period",
                 text_auto=".1f")
    fig.update_layout(yaxis_title="Late %")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Rider Cost per Order by Hour")
fig = px.line(load_rider_cost(), x="hour", y="rider_cost_per_order",
              markers=True)
fig.update_layout(yaxis_title="₹ per order")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Margin % by Hour")
mh = df.groupby("hour").agg(margin=("margin_pct", "mean"),
                            orders=("order_id", "count")).reset_index()
fig = px.bar(mh, x="hour", y="margin")
st.plotly_chart(fig, use_container_width=True)
