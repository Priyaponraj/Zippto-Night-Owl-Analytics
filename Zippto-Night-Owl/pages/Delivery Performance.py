
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Delivery Performance",
    page_icon="🚴",
    layout="wide"
)

st.title("🚴 Night Delivery Performance")
st.caption(
    "Analysis of actual delivery duration against promised delivery time."
)

LAUNCH_DATE = "2026-09-28"

# --------------------------------------------------
# 2. FIND CLEANED DATA FOLDER
# --------------------------------------------------

CURRENT_DIR = Path(__file__).resolve().parent

DATA_DIR_CANDIDATES = [
    CURRENT_DIR.parent / "data" / "cleaned",
    CURRENT_DIR / "data" / "cleaned",
]

DATA_DIR = next(
    (
        folder for folder in DATA_DIR_CANDIDATES
        if (folder / "orders_clean.csv").exists()
    ),
    DATA_DIR_CANDIDATES[0]
)

# --------------------------------------------------
# 3. LOAD DATA
# --------------------------------------------------

@st.cache_data
def load_data(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Orders file not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    required_columns = {
        "order_id",
        "city",
        "status",
        "created_at",
        "delivered_minutes",
        "promised_minutes"
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    # Parse cleaned IST timestamps.
    # Do not convert UTC to IST again.
    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    # Convert delivery values to numeric
    df["delivered_minutes"] = pd.to_numeric(
        df["delivered_minutes"],
        errors="coerce"
    )

    df["promised_minutes"] = pd.to_numeric(
        df["promised_minutes"],
        errors="coerce"
    )

    return df


try:
    orders = load_data(DATA_DIR / "orders_clean.csv")

    st.success("Delivery performance data loaded successfully!")

except Exception as e:
    st.error(f"Unable to load data: {e}")
    st.stop()


# --------------------------------------------------
# 4. FILTER VALID DELIVERED ORDERS
# --------------------------------------------------

orders["clean_status"] = (
    orders["status"]
    .astype("string")
    .str.strip()
    .str.upper()
)

valid_mask = (
    (orders["clean_status"] == "DELIVERED") &
    orders["created_at"].notna() &
    orders["delivered_minutes"].notna() &
    orders["promised_minutes"].notna() &
    (orders["delivered_minutes"] >= 0) &
    (orders["promised_minutes"] > 0)
)

# Exclude test orders only when the column exists.
if "is_test" in orders.columns:

    test_values = (
        orders["is_test"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    valid_mask &= ~test_values.isin(
        ["true", "1", "yes"]
    )

orders = orders.loc[valid_mask].copy()


# --------------------------------------------------
# 5. FILTER SINCE LAUNCH
# --------------------------------------------------

orders = orders[
    orders["created_at"] >= pd.Timestamp(LAUNCH_DATE)
].copy()

if orders.empty:
    st.warning(
        "No valid delivered orders found after the launch date."
    )
    st.stop()


# --------------------------------------------------
# 6. NIGHT / DAY CLASSIFICATION
# --------------------------------------------------

orders["hour"] = orders["created_at"].dt.hour

orders["period"] = orders["hour"].apply(
    lambda hour: "Night" if 0 <= hour < 4 else "Day"
)


# --------------------------------------------------
# 7. DELIVERY PERFORMANCE CALCULATIONS
# --------------------------------------------------

orders["delay_minutes"] = (
    orders["delivered_minutes"] -
    orders["promised_minutes"]
)

orders["delivery_status"] = (
    orders["delay_minutes"]
    .apply(lambda x: "Late" if x > 0 else "On Time")
)

night_orders = orders[
    orders["period"] == "Night"
].copy()

day_orders = orders[
    orders["period"] == "Day"
].copy()

if night_orders.empty:
    st.warning("No valid night delivery records found.")
    st.stop()


# --------------------------------------------------
# 8. KEY METRICS
# --------------------------------------------------

total_night = len(night_orders)

avg_delivery = night_orders["delivered_minutes"].mean()

avg_promised = night_orders["promised_minutes"].mean()

late_orders = int(
    (night_orders["delay_minutes"] > 0).sum()
)

on_time_orders = int(
    (night_orders["delay_minutes"] <= 0).sum()
)

late_rate = (
    late_orders / total_night * 100
)

on_time_rate = (
    on_time_orders / total_night * 100
)


# --------------------------------------------------
# 9. KPI DISPLAY
# --------------------------------------------------

st.header("📊 Night Delivery KPIs")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Night Delivered Orders",
    f"{total_night:,}"
)

c2.metric(
    "Average Delivery Time",
    f"{avg_delivery:.2f} min"
)

c3.metric(
    "Average Promised Time",
    f"{avg_promised:.2f} min"
)

c4.metric(
    "Late Delivery Rate",
    f"{late_rate:.2f}%"
)

c5, c6 = st.columns(2)

c5.metric(
    "On-Time Delivery Rate",
    f"{on_time_rate:.2f}%"
)

c6.metric(
    "On-Time Deliveries",
    f"{on_time_orders:,}"
)

st.divider()


# --------------------------------------------------
# 10. ON-TIME VS LATE DELIVERY
# --------------------------------------------------

st.subheader("1. On-Time vs Late Deliveries")

delivery_counts = (
    night_orders["delivery_status"]
    .value_counts()
    .rename_axis("Delivery Status")
    .reset_index(name="Orders")
)

fig = px.pie(
    delivery_counts,
    names="Delivery Status",
    values="Orders",
    hole=0.45,
    title="Night Delivery Status Distribution"
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 11. NIGHT VS DAY DELIVERY TIME
# --------------------------------------------------

st.subheader("2. Night vs Day Average Delivery Time")

period_summary = (
    orders.groupby("period")
    .agg(
        total_orders=("order_id", "nunique"),
        avg_delivery_minutes=("delivered_minutes", "mean"),
        avg_promised_minutes=("promised_minutes", "mean"),
        on_time_orders=("delay_minutes", lambda x: (x <= 0).sum()),
        late_orders=("delay_minutes", lambda x: (x > 0).sum())
    )
    .reset_index()
)

period_summary["on_time_rate_pct"] = (
    period_summary["on_time_orders"] /
    period_summary["total_orders"] * 100
)

period_summary["late_rate_pct"] = (
    period_summary["late_orders"] /
    period_summary["total_orders"] * 100
)

fig = px.bar(
    period_summary,
    x="period",
    y=[
        "avg_delivery_minutes",
        "avg_promised_minutes"
    ],
    barmode="group",
    title="Average Actual vs Promised Delivery Time",
    labels={
        "period": "Period",
        "value": "Minutes",
        "variable": "Delivery Metric"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    period_summary.round(2),
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 12. CITY-WISE NIGHT DELIVERY
# --------------------------------------------------

st.subheader("3. City-Wise Night Delivery Performance")

city_summary = (
    night_orders.groupby("city")
    .agg(
        total_orders=("order_id", "nunique"),
        avg_delivery_minutes=("delivered_minutes", "mean"),
        avg_promised_minutes=("promised_minutes", "mean"),
        avg_delay_minutes=("delay_minutes", "mean"),
        late_orders=("delay_minutes", lambda x: (x > 0).sum()),
        on_time_orders=("delay_minutes", lambda x: (x <= 0).sum())
    )
    .reset_index()
)

city_summary["late_rate_pct"] = (
    city_summary["late_orders"] /
    city_summary["total_orders"] * 100
)

city_summary["on_time_rate_pct"] = (
    city_summary["on_time_orders"] /
    city_summary["total_orders"] * 100
)

st.dataframe(
    city_summary.round(2),
    use_container_width=True,
    hide_index=True
)

fig = px.bar(
    city_summary.sort_values(
        "late_rate_pct",
        ascending=False
    ),
    x="city",
    y="late_rate_pct",
    title="Night Late Delivery Rate by City",
    labels={
        "city": "City",
        "late_rate_pct": "Late Delivery Rate (%)"
    },
    text_auto=".2f"
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 13. NIGHT DELIVERY TIME DISTRIBUTION
# --------------------------------------------------

st.subheader("4. Night Delivery Time Distribution")

fig = px.histogram(
    night_orders,
    x="delivered_minutes",
    nbins=30,
    title="Distribution of Night Delivery Duration",
    labels={
        "delivered_minutes": "Delivery Time (Minutes)"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 14. BUSINESS INSIGHTS
# --------------------------------------------------

st.subheader("5. Business Insights")

st.write(
    f"- Average night delivery time is **{avg_delivery:.2f} minutes**."
)

st.write(
    f"- Average promised delivery time is **{avg_promised:.2f} minutes**."
)

st.write(
    f"- **{late_rate:.2f}%** of night deliveries exceeded the promised time."
)

st.write(
    f"- **{on_time_rate:.2f}%** of night deliveries met or beat the promised time."
)

st.write(
    f"- **{on_time_orders:,}** night deliveries were on time or faster."
)

if not city_summary.empty:

    worst_city = city_summary.sort_values(
        "late_rate_pct",
        ascending=False
    ).iloc[0]

    best_city = city_summary.sort_values(
        "late_rate_pct",
        ascending=True
    ).iloc[0]

    st.info(
        f"{worst_city['city']} has the highest night late-delivery rate "
        f"at {worst_city['late_rate_pct']:.2f}%, while "
        f"{best_city['city']} has the lowest at "
        f"{best_city['late_rate_pct']:.2f}%."
    )


# --------------------------------------------------
# 15. NIGHT DELIVERY RECORDS
# --------------------------------------------------

with st.expander("View Night Delivery Records"):

    display_columns = [
        "order_id",
        "city",
        "created_at",
        "promised_minutes",
        "delivered_minutes",
        "delay_minutes",
        "delivery_status"
    ]

    st.dataframe(
        night_orders[display_columns].sort_values(
            "created_at",
            ascending=False
        ),
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# 16. DATA VALIDATION
# --------------------------------------------------

st.subheader("✅ Data Validation")

validation_data = pd.DataFrame({
    "Metric": [
        "Valid delivered orders since launch",
        "Night delivered orders",
        "Day delivered orders",
        "Orders with valid delivery duration"
    ],
    "Value": [
        len(orders),
        len(night_orders),
        len(day_orders),
        len(orders)
    ]
})

st.dataframe(
    validation_data,
    use_container_width=True,
    hide_index=True
)

if len(night_orders) + len(day_orders) == len(orders):
    st.success("Night and Day order classification validation passed.")
else:
    st.error("Night and Day order classification validation failed.")
