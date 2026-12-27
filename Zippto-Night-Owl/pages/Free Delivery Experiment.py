# pages/5_Free_Delivery_Experiment.py
import streamlit as st
import pandas as pd
import plotly.express as px
from utils import load_enriched

st.title("🆓 Free Delivery Experiment")
st.caption("Compares orders where delivery_fee = 0 vs delivery_fee > 0. "
           "If no free-delivery orders exist, falls back to a promo-code analysis.")

df = load_enriched()
free = df[df["delivery_fee"] == 0]
paid = df[df["delivery_fee"] > 0]

if len(free) == 0:
    st.info("No free-delivery orders (delivery_fee = 0) found. "
            "Showing promo-code analysis instead.")
    promos = (df.groupby("promo_code")
                .agg(Orders=("order_id", "count"),
                     Avg_GMV=("gmv", "mean"),
                     Avg_Discount=("discount", "mean"))
                .reset_index()
                .round(2))
    st.dataframe(promos.sort_values("Orders", ascending=False),
                 use_container_width=True, hide_index=True)

    with_promo = df[df["promo_code"] != "NONE"]
    no_promo = df[df["promo_code"] == "NONE"]
    c1, c2, c3 = st.columns(3)
    c1.metric("With Promo Orders", f"{len(with_promo):,}")
    c2.metric("Avg GMV (Promo)", f"₹{with_promo['gmv'].mean():.0f}")
    c3.metric("Avg GMV (No Promo)", f"₹{no_promo['gmv'].mean():.0f}")

    fig = px.box(df, x=df["promo_code"] != "NONE", y="gmv",
                 labels={"x": "Has Promo"})
    st.plotly_chart(fig, use_container_width=True)
else:
    combined = pd.concat([
        free.assign(group="Free Delivery"),
        paid.assign(group="Paid Delivery"),
    ])

    c1, c2, c3 = st.columns(3)
    c1.metric("Free Orders", f"{len(free):,}")
    c2.metric("Free AOV", f"₹{free['gmv'].mean():.0f}")
    c3.metric("Paid AOV", f"₹{paid['gmv'].mean():.0f}")

    c1, c2 = st.columns(2)
    with c1:
        fig = px.box(combined, x="group", y="gmv", color="group",
                     title="GMV by Group")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.box(combined, x="group", y="delivered_minutes",
                     color="group", title="Delivery Time by Group")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Order Volume Trend")
    tr = combined.groupby(["month", "group"]).size().reset_index(name="orders")
    fig = px.line(tr, x="month", y="orders", color="group", markers=True)
    st.plotly_chart(fig, use_container_width=True)
