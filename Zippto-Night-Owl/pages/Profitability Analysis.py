# pages/7_Profitability_Analysis.py
import streamlit as st
import plotly.express as px
from utils import load_delivered, load_city_night_profitability

st.set_page_config(page_title="Profitability Analysis", page_icon="💵", layout="wide")

st.title("💵 Profitability Analysis")
st.caption(
    "Order Contribution = (22% × Net Revenue) + Delivery Fee − Rider Cost − ₹7 Packaging Cost "
    "(delivered orders since launch)."
)

df = load_delivered()

if df.empty:
    st.warning("No delivered post-launch orders available.")
    st.stop()

total_rev = df["net_revenue"].sum()
total_cost = df["rider_cost_per_order"].fillna(0).sum()
total_cm = df["order_contribution"].sum()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Revenue", f"₹{total_rev:,.0f}")
c2.metric("Rider Cost", f"₹{total_cost:,.0f}")
c3.metric("Order Contribution", f"₹{total_cm:,.0f}")
c4.metric(
    "Margin %",
    f"{(total_cm / total_rev * 100):.1f}%" if total_rev else "—"
)

st.divider()

st.subheader("Order Contribution by City")
pc = (
    df.groupby("city")
      .agg(
          Contribution=("order_contribution", "sum"),
          Revenue=("net_revenue", "sum"),
      )
      .reset_index()
)
pc["Margin %"] = (pc["Contribution"] / pc["Revenue"] * 100).round(1)
fig = px.bar(pc, x="city", y="Contribution", color="city", text_auto=".2s")
st.plotly_chart(fig, use_container_width=True)
st.dataframe(pc, use_container_width=True, hide_index=True)

st.subheader("Order Contribution by Hour")
ph = (
    df.groupby("hour")
      .agg(Contribution=("order_contribution", "sum"), Orders=("order_id", "count"))
      .reset_index()
)
fig = px.bar(ph, x="hour", y="Contribution", text_auto=".2s")
fig.update_xaxes(dtick=1)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Cumulative Order Contribution Over Time")
cum = df.groupby("order_date")["order_contribution"].sum().cumsum().reset_index()
fig = px.area(cum, x="order_date", y="order_contribution")
st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader("City-wise Night Profitability (incl. Fixed Store Cost)")
night_prof = load_city_night_profitability()
if not night_prof.empty:
    st.dataframe(night_prof, use_container_width=True, hide_index=True)
else:
    st.info("No Night Owl orders available for city profitability calculation.")
