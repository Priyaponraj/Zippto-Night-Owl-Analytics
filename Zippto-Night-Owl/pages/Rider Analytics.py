# pages/10_Rider_Analytics.py
import streamlit as st
import plotly.express as px
from utils import load_enriched, load_rider_cost

st.title("🛵 Rider Analytics")
df = load_enriched()
cost = load_rider_cost()

st.subheader("Rider Cost per Order by Hour")
fig = px.line(cost, x="hour", y="rider_cost_per_order", markers=True)
fig.update_layout(yaxis_title="₹ per order")
st.plotly_chart(fig, use_container_width=True)

c1, c2, c3 = st.columns(3)
c1.metric("Active Riders", f"{df['rider_id'].nunique():,}")
c2.metric("Avg Orders/Rider",
          f"{len(df)/max(df['rider_id'].nunique(),1):.1f}")
c3.metric("Avg Rider Cost", f"₹{df['rider_cost_per_order'].mean():.0f}")

st.subheader("Riders per City")
rc = df.groupby("city")["rider_id"].nunique().reset_index(name="riders")
fig = px.bar(rc, x="city", y="riders", color="city", text_auto=True)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Top 20 Riders by Orders (coloured by late %)")
perf = (df.groupby("rider_id")
          .agg(Orders=("order_id", "count"),
               Avg_Delivery=("delivered_minutes", "mean"),
               Late_Rate=("is_late", "mean"))
          .reset_index()
          .sort_values("Orders", ascending=False)
          .head(20))
perf["Late_Rate"] *= 100
fig = px.bar(perf, x="rider_id", y="Orders",
             color="Late_Rate", text_auto=True,
             color_continuous_scale="Reds")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Delivery Time Distribution — Top 10 Riders")
top10 = df["rider_id"].value_counts().head(10).index.tolist()
fig = px.box(df[df["rider_id"].isin(top10)], x="rider_id",
             y="delivered_minutes")
st.plotly_chart(fig, use_container_width=True)
