# pages/2_City_Performance.py
import streamlit as st
import plotly.express as px
from utils import load_enriched

st.title("🏙️ City Performance")
df = load_enriched()

city = (df.groupby("city")
          .agg(Orders=("order_id", "count"),
               GMV=("gmv", "sum"),
               AOV=("gmv", "mean"),
               Refund_Rate=("is_refund", "mean"),
               Late_Rate=("is_late", "mean"),
               Avg_Delivery=("delivered_minutes", "mean"))
          .reset_index())
city["Refund_Rate"] *= 100
city["Late_Rate"] *= 100
city[["AOV", "Avg_Delivery"]] = city[["AOV", "Avg_Delivery"]].round(1)
city[["Refund_Rate", "Late_Rate"]] = city[["Refund_Rate", "Late_Rate"]].round(2)

st.dataframe(city.sort_values("Orders", ascending=False),
             use_container_width=True, hide_index=True)

c1, c2 = st.columns(2)
with c1:
    fig = px.bar(city, x="city", y="GMV", color="city", text_auto=".2s",
                 title="GMV by City")
    st.plotly_chart(fig, use_container_width=True)
with c2:
    fig = px.bar(city, x="city", y="Late_Rate", color="city",
                 text_auto=".1f", title="Late Rate (%)")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("GMV Trend by City")
trend = df.groupby(["month", "city"])["gmv"].sum().reset_index()
fig = px.line(trend, x="month", y="gmv", color="city", markers=True)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Refund Rate by City")
ref = df.groupby("city")["is_refund"].mean().reset_index()
ref["is_refund"] *= 100
fig = px.bar(ref, x="city", y="is_refund", color="city", text_auto=".2f",
             title="Refund Rate (%)")
st.plotly_chart(fig, use_container_width=True)
