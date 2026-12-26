
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Night vs Day Performance",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Night vs Day Performance")
st.caption(
    "Compare Zippto's midnight delivery operations with daytime operations"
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
def load_orders(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    required_columns = {
        "order_id",
        "customer_id",
        "created_at",
        "status",
        "gmv",
        "discount",
        "delivery_fee"
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    # Cleaned timestamps are already IST.
    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    # Convert financial columns to numeric.
    for column in ["gmv", "discount", "delivery_fee"]:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    return df


try:
    orders = load_orders(DATA_DIR / "orders_clean.csv")
    st.success("Orders dataset loaded successfully!")

except Exception as e:
    st.error(f"Unable to load orders: {e}")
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

orders = orders[
    (orders["clean_status"] == "DELIVERED") &
    orders["created_at"].notna() &
    orders["gmv"].notna()
].copy()

# Exclude test orders if the column exists.
if "is_test" in orders.columns:

    test_values = (
        orders["is_test"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    orders = orders[
        ~test_values.isin(["true", "1", "yes"])
    ].copy()


# --------------------------------------------------
# 5. FILTER SINCE LAUNCH
# --------------------------------------------------

orders = orders[
    orders["created_at"] >= pd.Timestamp(LAUNCH_DATE)
].copy()

if orders.empty:
    st.warning(
        "No delivered orders found after the launch date."
    )
    st.stop()


# --------------------------------------------------
# 6. CLASSIFY NIGHT AND DAY
# --------------------------------------------------

orders["hour"] = orders["created_at"].dt.hour

orders["period"] = orders["hour"].apply(
    lambda hour: "Night" if 0 <= hour < 4 else "Day"
)


# --------------------------------------------------
# 7. NIGHT VS DAY ANALYSIS
# --------------------------------------------------

performance = (
    orders.groupby("period")
    .agg(
        delivered_orders=("order_id", "nunique"),
        unique_customers=("customer_id", "nunique"),
        total_gmv=("gmv", "sum"),
        average_order_value=("gmv", "mean"),
        total_discount=("discount", "sum"),
        total_delivery_fee=("delivery_fee", "sum")
    )
    .reset_index()
)

# Consistent display order
period_order = ["Night", "Day"]

performance["period"] = pd.Categorical(
    performance["period"],
    categories=period_order,
    ordered=True
)

performance = performance.sort_values("period").reset_index(drop=True)


# --------------------------------------------------
# 8. DISPLAY SUMMARY
# --------------------------------------------------

st.header("📊 Night vs Day Summary")

display_performance = performance.copy()

money_columns = [
    "total_gmv",
    "average_order_value",
    "total_discount",
    "total_delivery_fee"
]

display_performance[money_columns] = (
    display_performance[money_columns].round(2)
)

st.dataframe(
    display_performance,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 9. KPI CALCULATIONS
# --------------------------------------------------

night = performance[
    performance["period"] == "Night"
]

day = performance[
    performance["period"] == "Day"
]

if not night.empty and not day.empty:

    night = night.iloc[0]
    day = day.iloc[0]

    night_orders = int(night["delivered_orders"])
    day_orders = int(day["delivered_orders"])

    night_gmv = float(night["total_gmv"])
    day_gmv = float(day["total_gmv"])

    night_customers = int(night["unique_customers"])
    day_customers = int(day["unique_customers"])

    total_orders = night_orders + day_orders

    night_share = (
        night_orders / total_orders * 100
        if total_orders > 0 else 0
    )

    day_share = (
        day_orders / total_orders * 100
        if total_orders > 0 else 0
    )

    st.divider()
    st.subheader("🌙 Key Performance Indicators")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Night Delivered Orders",
        f"{night_orders:,}"
    )

    col2.metric(
        "Day Delivered Orders",
        f"{day_orders:,}"
    )

    col3.metric(
        "Night Order Share",
        f"{night_share:.2f}%"
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Night AOV",
        f"₹{night['average_order_value']:,.2f}"
    )

    col5.metric(
        "Day AOV",
        f"₹{day['average_order_value']:,.2f}"
    )

    col6.metric(
        "Total Delivered Orders",
        f"{total_orders:,}"
    )


    # --------------------------------------------------
    # 10. ORDER VOLUME CHART
    # --------------------------------------------------

    st.divider()
    st.subheader("📦 Delivered Orders Comparison")

    fig_orders = px.bar(
        performance,
        x="period",
        y="delivered_orders",
        color="period",
        text="delivered_orders",
        title="Night vs Day Delivered Orders",
        labels={
            "period": "Period",
            "delivered_orders": "Delivered Orders"
        }
    )

    st.plotly_chart(
        fig_orders,
        use_container_width=True
    )


    # --------------------------------------------------
    # 11. ORDER SHARE CHART
    # --------------------------------------------------

    st.subheader("📊 Night vs Day Order Share")

    share_data = pd.DataFrame({
        "Period": ["Night", "Day"],
        "Order Share (%)": [night_share, day_share]
    })

    fig_share = px.pie(
        share_data,
        names="Period",
        values="Order Share (%)",
        hole=0.45,
        title="Delivered Order Share"
    )

    st.plotly_chart(
        fig_share,
        use_container_width=True
    )


    # --------------------------------------------------
    # 12. GMV COMPARISON
    # --------------------------------------------------

    st.subheader("💰 GMV Comparison")

    fig_gmv = px.bar(
        performance,
        x="period",
        y="total_gmv",
        color="period",
        text_auto=".2s",
        title="Night vs Day Gross Merchandise Value",
        labels={
            "period": "Period",
            "total_gmv": "GMV (₹)"
        }
    )

    st.plotly_chart(
        fig_gmv,
        use_container_width=True
    )


    # --------------------------------------------------
    # 13. AOV COMPARISON
    # --------------------------------------------------

    st.subheader("🛒 Average Order Value Comparison")

    aov_data = performance.copy()

    fig_aov = px.bar(
        aov_data,
        x="period",
        y="average_order_value",
        color="period",
        text_auto=".2f",
        title="Night vs Day Average Order Value",
        labels={
            "period": "Period",
            "average_order_value": "Average Order Value (₹)"
        }
    )

    st.plotly_chart(
        fig_aov,
        use_container_width=True
    )


    # --------------------------------------------------
    # 14. DISCOUNT AND DELIVERY FEE
    # --------------------------------------------------

    st.subheader("💸 Discount and Delivery Fee Comparison")

    cost_data = performance.melt(
        id_vars="period",
        value_vars=[
            "total_discount",
            "total_delivery_fee"
        ],
        var_name="Metric",
        value_name="Amount"
    )

    fig_cost = px.bar(
        cost_data,
        x="period",
        y="Amount",
        color="Metric",
        barmode="group",
        title="Discount vs Delivery Fee",
        labels={
            "period": "Period",
            "Amount": "Amount (₹)",
            "Metric": "Metric"
        }
    )

    st.plotly_chart(
        fig_cost,
        use_container_width=True
    )


    # --------------------------------------------------
    # 15. BUSINESS INSIGHTS
    # --------------------------------------------------

    st.divider()
    st.subheader("💡 Business Insights")

    st.write(
        f"- Night operations contributed **{night_share:.2f}%** "
        f"of delivered orders since launch."
    )

    st.write(
        f"- Night GMV: **₹{night_gmv:,.2f}**."
    )

    st.write(
        f"- Day GMV: **₹{day_gmv:,.2f}**."
    )

    st.write(
        f"- Night AOV: **₹{night['average_order_value']:,.2f}**."
    )

    st.write(
        f"- Day AOV: **₹{day['average_order_value']:,.2f}**."
    )

    if night["average_order_value"] < day["average_order_value"]:

        st.info(
            "Night average order value is lower than daytime AOV. "
            "Consider reviewing night-time basket size and promotions."
        )

    else:

        st.info(
            "Night average order value is higher than or equal to "
            "daytime AOV."
        )


else:

    st.warning(
        "Both Night and Day delivered orders are required "
        "for a complete comparison."
    )


# --------------------------------------------------
# 16. VALIDATION
# --------------------------------------------------

st.divider()
st.subheader("✅ Data Validation")

validation = pd.DataFrame({
    "Metric": [
        "Valid delivered orders since launch",
        "Night orders",
        "Day orders"
    ],
    "Value": [
        len(orders),
        len(orders[orders["period"] == "Night"]),
        len(orders[orders["period"] == "Day"])
    ]
})

st.dataframe(
    validation,
    use_container_width=True,
    hide_index=True
)

if (
    len(orders[orders["period"] == "Night"]) +
    len(orders[orders["period"] == "Day"])
    == len(orders)
):
    st.success("Night and Day classification validation passed.")


# --------------------------------------------------
# 17. CLOSE / END
# --------------------------------------------------

