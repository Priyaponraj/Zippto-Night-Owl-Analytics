# app.py — Zippto Night Owl: Business Overview
import streamlit as st
import pandas as pd
import plotly.express as px

from utils import load_enriched

# ---- constants (fallback if utils doesn't export them) ----
try:
    from utils import load_delivered, LAUNCH_DATE, NIGHT_START_HOUR, NIGHT_END_HOUR
except ImportError:
    LAUNCH_DATE = "2026-09-28"
    NIGHT_START_HOUR, NIGHT_END_HOUR = 0, 4

    def load_delivered():
        d = load_enriched()
        d = d[d["status"].astype(str).str.upper().str.strip() == "DELIVERED"]
        d["created_at"] = pd.to_datetime(d["created_at"], errors="coerce")
        return d[d["created_at"] >= pd.Timestamp(LAUNCH_DATE)]

st.set_page_config(
    page_title="Zippto Night Owl — Business Overview",
    page_icon="🦉",
    layout="wide",
)

st.title("🦉 Zippto Night Owl: Are Late-Night Orders Making or Losing Money?")
st.subheader("📊 Business Overview")
st.caption(
    f"Delivered orders since launch ({LAUNCH_DATE}) • "
    f"Night window = {NIGHT_START_HOUR:02d}:00–{NIGHT_END_HOUR-1:02d}:59 IST"
)

# ------------------------------------------------------------------
# DATA
# ------------------------------------------------------------------
all_orders = load_enriched().copy()      # every row (for status mix & refund rate)
df = load_delivered().copy()             # delivered + post-launch (for KPIs)

# Make sure date columns are datetime
all_orders["created_at"] = pd.to_datetime(all_orders["created_at"], errors="coerce")
all_orders["order_date"] = pd.to_datetime(all_orders["order_date"], errors="coerce")
df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

# ------------------------------------------------------------------
# SIDEBAR FILTERS
# ------------------------------------------------------------------
with st.sidebar:
    st.header("Filters")

    cities = sorted(df["city"].dropna().unique().tolist())
    selected = st.multiselect("City", cities, default=cities)

    df = df[df["city"].isin(selected)]
    all_orders = all_orders[all_orders["city"].isin(selected)]

    if not df.empty:
        min_d = df["created_at"].min().date()
        max_d = df["created_at"].max().date()
        picked = st.date_input("Date range", (min_d, max_d))
        if isinstance(picked, tuple) and len(picked) == 2:
            start = pd.Timestamp(picked[0])
            end = pd.Timestamp(picked[1]) + pd.Timedelta(days=1)
            df = df[(df["created_at"] >= start) & (df["created_at"] < end)]
            all_orders = all_orders[
                (all_orders["created_at"] >= start) & (all_orders["created_at"] < end)
            ]

if df.empty:
    st.warning("No delivered orders match the current filters.")
    st.stop()

# period column (Night 00–03 / Day 04–23)
if "period" not in df.columns:
    df["period"] = df["hour"].apply(
        lambda h: "Night" if NIGHT_START_HOUR <= h < NIGHT_END_HOUR else "Day"
    )

# Refund rate on all filtered orders (refunded GMV as % of total GMV)
status_series = all_orders["status"].astype(str).str.upper().str.strip()
if "is_refund" in all_orders.columns:
    refund_mask = all_orders["is_refund"].astype(bool) | (status_series == "REFUNDED")
else:
    refund_mask = status_series == "REFUNDED"

total_gmv_all = all_orders["gmv"].sum()
refunded_gmv_all = all_orders.loc[refund_mask, "gmv"].sum()
refund_rate = (refunded_gmv_all / total_gmv_all * 100) if total_gmv_all else 0.0

# ------------------------------------------------------------------
# KPI ROW (split into 2 rows of 3-4 so values never truncate)
# ------------------------------------------------------------------
c1, c2, c3 = st.columns(3)
c1.metric("Delivered Orders", f"{len(df):,}")
c2.metric("Total GMV", f"₹{df['gmv'].sum():,.0f}")
c3.metric("Avg Order Value", f"₹{df['gmv'].mean():,.0f}")

c4, c5, c6, c7 = st.columns(4)
c4.metric("On-Time %", f"{(~df['is_late']).mean() * 100:.1f}%")
c5.metric("Refund Rate", f"{refund_rate:.2f}%")
night_share = (df["period"] == "Night").mean() * 100
c6.metric("Night Order Share", f"{night_share:.1f}%")

if "order_contribution" in df.columns:
    cm = df["order_contribution"].sum()
    c7.metric("Total Order Contribution", f"₹{cm:,.0f}")

st.divider()

# ------------------------------------------------------------------
# ROW 1 — City & Source
# ------------------------------------------------------------------
c1, c2 = st.columns(2)

with c1:
    st.subheader("Delivered Orders by City")
    city = df.groupby("city").agg(Orders=("order_id", "count")).reset_index()
    fig = px.bar(city, x="city", y="Orders", text="Orders", color="city")
    st.plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("Orders by Source System")
    src = df.groupby("source_system").agg(Orders=("order_id", "count")).reset_index()
    fig = px.pie(src, names="source_system", values="Orders", hole=0.45)
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------
# DAILY TREND
# ------------------------------------------------------------------
st.subheader("Daily Delivered Order Trend")
daily = df.groupby("order_date").size().reset_index(name="Orders")
fig = px.line(daily, x="order_date", y="Orders", markers=True)
st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------
# ROW 2 — Hourly & Status
# ------------------------------------------------------------------
c1, c2 = st.columns(2)

with c1:
    st.subheader("Orders by Hour of Day (Night 00–03 highlighted)")
    hourly = df.groupby(["hour", "period"]).size().reset_index(name="Orders")
    fig = px.bar(
        hourly, x="hour", y="Orders", color="period",
        text="Orders", color_discrete_map={"Night": "#1f3a93", "Day": "#63b3ed"}
    )
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("Status Distribution (all orders)")
    stt = all_orders.groupby("status").size().reset_index(name="Orders")
    fig = px.pie(stt, names="status", values="Orders", hole=0.45)
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------
# NIGHT VS DAY QUICK SPLIT
# ------------------------------------------------------------------
st.subheader("Night vs Day (Delivered)")
nd = (df.groupby("period")
        .agg(Orders=("order_id", "count"),
             GMV=("gmv", "sum"),
             AOV=("gmv", "mean"))
        .reset_index()
        .round(2))
st.dataframe(nd, use_container_width=True, hide_index=True)

fig = px.bar(nd, x="period", y="Orders", color="period", text="Orders")
st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Business Overview uses delivered orders on/after launch (Refund Rate uses all filtered orders' GMV) — "
    "consistent with the Night Owl dashboard validation "
    "(Night = 29,343 • Day = 144,383 • Total = 173,726 for the full dataset)."
)
