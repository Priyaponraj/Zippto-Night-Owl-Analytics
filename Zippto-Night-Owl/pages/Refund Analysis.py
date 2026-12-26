
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Refund Analysis",
    page_icon="💸",
    layout="wide"
)

st.title("💸 Refund Analysis")
st.caption(
    "Analyze refund amounts, refund rates, and city-wise "
    "refund performance across Night and Day operations."
)

LAUNCH_DATE = pd.Timestamp("2026-09-28")
NIGHT_START = 0
NIGHT_END = 4


# --------------------------------------------------
# 1. FIND DATA FOLDER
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

ORDERS_FILE = DATA_DIR / "orders_clean.csv"


# --------------------------------------------------
# 2. LOAD AND CLEAN DATA
# --------------------------------------------------

@st.cache_data
def load_data(file_path):

    df = pd.read_csv(file_path)

    required_columns = [
        "order_id",
        "created_at",
        "status",
        "city",
        "gmv",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Standardize text columns
    for col in ["order_id", "status", "city"]:
        df[col] = (
            df[col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    df["status"] = df["status"].str.upper()

    # Convert GMV to numeric
    df["gmv"] = pd.to_numeric(
        df["gmv"],
        errors="coerce"
    )

    # Parse timestamps directly.
    # orders_clean.csv timestamps are already in IST.
    df["created_at_ist"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    # Optional test-order filter
    if "is_test" in df.columns:
        df["is_test"] = (
            df["is_test"]
            .fillna(False)
            .astype(str)
            .str.lower()
            .isin(["true", "1", "yes"])
        )
    else:
        df["is_test"] = False

    # Identify refund records
    if "is_refund" in df.columns:
        df["is_refund"] = (
            df["is_refund"]
            .fillna(False)
            .astype(str)
            .str.lower()
            .isin(["true", "1", "yes"])
        )
    else:
        # Fallback only if is_refund is unavailable
        df["is_refund"] = (
            df["order_id"].str.endswith("-R")
        )

    # Use original_order_id when available.
    if "original_order_id" not in df.columns:
        df["original_order_id"] = None

    df["original_order_id"] = (
        df["original_order_id"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Fallback for refund IDs ending in -R
    fallback_original_id = (
        df["order_id"].str[:-2]
    )

    missing_original_id = (
        df["original_order_id"].eq("")
    )

    fallback_mask = (
        df["is_refund"] &
        df["order_id"].str.endswith("-R") &
        missing_original_id
    )

    df.loc[
        fallback_mask,
        "original_order_id"
    ] = fallback_original_id[fallback_mask]

    return df


if not ORDERS_FILE.exists():
    st.error(
        f"Could not find orders_clean.csv at: {ORDERS_FILE}"
    )
    st.stop()

try:
    orders = load_data(str(ORDERS_FILE))
except Exception as e:
    st.error(f"Error loading data: {e}")
    st.stop()


# --------------------------------------------------
# 3. FILTER VALID PRODUCTION RECORDS
# --------------------------------------------------

orders = orders[
    (~orders["is_test"]) &
    (orders["created_at_ist"].notna())
].copy()

# Original delivered orders
delivered = orders[
    (orders["status"] == "DELIVERED") &
    (~orders["is_refund"])
].copy()

# Filter original delivered orders since launch
delivered = delivered[
    delivered["created_at_ist"] >= LAUNCH_DATE
].copy()

# Remove rows without an order ID
delivered = delivered[
    delivered["order_id"].ne("")
].copy()

# Avoid counting duplicate original orders.
# The cleaned dataset is expected to have one row per order.
delivered = delivered.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()

# Original order ID for matching
delivered["original_order_id"] = delivered["order_id"]


# --------------------------------------------------
# 4. IDENTIFY AND MATCH REFUNDS
# --------------------------------------------------

refund_rows = orders[
    orders["is_refund"]
].copy()

refund_rows = refund_rows[
    refund_rows["original_order_id"].ne("")
].copy()

# Original order details for matching
original_details = delivered[
    [
        "order_id",
        "city",
        "created_at_ist",
    ]
].rename(
    columns={
        "order_id": "original_order_id",
        "city": "original_city",
        "created_at_ist": "original_created_at",
    }
)

# Match refunds to original delivered orders
refunds = refund_rows.merge(
    original_details,
    on="original_order_id",
    how="inner",
    validate="many_to_one"
)

# Use original order details
refunds["city"] = refunds["original_city"]

refunds["order_created_at"] = (
    refunds["original_created_at"]
)

# Refund GMV displayed as positive amount
refunds["refund_gmv"] = (
    refunds["gmv"].abs().fillna(0)
)


# --------------------------------------------------
# 5. CLASSIFY NIGHT AND DAY
# --------------------------------------------------

delivered["hour"] = (
    delivered["created_at_ist"].dt.hour
)

delivered["period"] = "Day"

delivered.loc[
    delivered["hour"].between(
        NIGHT_START,
        NIGHT_END - 1
    ),
    "period"
] = "Night"

# Refunds inherit the original order's period
refunds["hour"] = (
    refunds["order_created_at"].dt.hour
)

refunds["period"] = "Day"

refunds.loc[
    refunds["hour"].between(
        NIGHT_START,
        NIGHT_END - 1
    ),
    "period"
] = "Night"


# --------------------------------------------------
# 6. CALCULATE DELIVERED GMV
# --------------------------------------------------

delivered["delivered_gmv"] = (
    delivered["gmv"].fillna(0)
)


# --------------------------------------------------
# 7. PERIOD-WISE DELIVERED SUMMARY
# --------------------------------------------------

delivered_summary = (
    delivered.groupby("period")
    .agg(
        delivered_orders=("order_id", "nunique"),
        delivered_gmv=("delivered_gmv", "sum")
    )
)

# Ensure both Night and Day appear
delivered_summary = delivered_summary.reindex(
    ["Night", "Day"],
    fill_value=0
)


# --------------------------------------------------
# 8. PERIOD-WISE REFUND SUMMARY
# --------------------------------------------------

refund_summary = (
    refunds.groupby("period")
    .agg(
        refund_orders=("original_order_id", "nunique"),
        refunded_gmv=("refund_gmv", "sum")
    )
)

refund_summary = refund_summary.reindex(
    ["Night", "Day"],
    fill_value=0
)


# --------------------------------------------------
# 9. COMBINE SUMMARIES
# --------------------------------------------------

summary = delivered_summary.join(
    refund_summary,
    how="left"
).reset_index(names="period")

summary["refund_orders"] = (
    summary["refund_orders"].fillna(0)
)

summary["refunded_gmv"] = (
    summary["refunded_gmv"].fillna(0)
)

# GMV refund rate
summary["refund_rate_pct"] = (
    summary["refunded_gmv"]
    .div(summary["delivered_gmv"].replace(0, pd.NA))
    .mul(100)
    .fillna(0)
)

# Refund order rate
summary["refund_order_rate_pct"] = (
    summary["refund_orders"]
    .div(summary["delivered_orders"].replace(0, pd.NA))
    .mul(100)
    .fillna(0)
)


# --------------------------------------------------
# 10. KEY METRICS
# --------------------------------------------------

night_summary = summary[
    summary["period"] == "Night"
].iloc[0]

day_summary = summary[
    summary["period"] == "Day"
].iloc[0]

night_refund_rate = float(
    night_summary["refund_rate_pct"]
)

night_refunded_gmv = float(
    night_summary["refunded_gmv"]
)

night_refund_orders = int(
    night_summary["refund_orders"]
)

night_delivered_orders = int(
    night_summary["delivered_orders"]
)


# --------------------------------------------------
# 11. DISPLAY KPI CARDS
# --------------------------------------------------

st.subheader("Night Refund KPIs")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Night Delivered Orders",
    f"{night_delivered_orders:,}"
)

c2.metric(
    "Night Refund Orders",
    f"{night_refund_orders:,}"
)

c3.metric(
    "Night Refunded GMV",
    f"₹{night_refunded_gmv:,.2f}"
)

c4.metric(
    "Night GMV Refund Rate",
    f"{night_refund_rate:.2f}%"
)

st.divider()


# --------------------------------------------------
# 12. NIGHT VS DAY REFUND RATE
# --------------------------------------------------

st.subheader("1. Night vs Day GMV Refund Rate")

fig = px.bar(
    summary,
    x="period",
    y="refund_rate_pct",
    color="period",
    text_auto=".2f",
    title="GMV Refund Rate by Period",
    labels={
        "period": "Period",
        "refund_rate_pct": "GMV Refund Rate (%)"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 13. REFUND SUMMARY TABLE
# --------------------------------------------------

st.subheader("2. Refund Summary")

display_summary = summary[
    [
        "period",
        "delivered_orders",
        "refund_orders",
        "delivered_gmv",
        "refunded_gmv",
        "refund_rate_pct",
        "refund_order_rate_pct",
    ]
].copy()

display_summary.columns = [
    "Period",
    "Delivered Orders",
    "Refund Orders",
    "Delivered GMV",
    "Refunded GMV",
    "GMV Refund Rate (%)",
    "Refund Order Rate (%)",
]

st.dataframe(
    display_summary.round(2),
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 14. CITY-WISE NIGHT REFUND ANALYSIS
# --------------------------------------------------

st.subheader("3. City-Wise Night Refund Analysis")

night_delivered = delivered[
    delivered["period"] == "Night"
].copy()

night_refunds = refunds[
    refunds["period"] == "Night"
].copy()

# City-wise delivered GMV
city_delivered = (
    night_delivered.groupby("city")
    .agg(
        delivered_orders=("order_id", "nunique"),
        delivered_gmv=("delivered_gmv", "sum")
    )
    .reset_index()
)

# City-wise refunded GMV
city_refunds = (
    night_refunds.groupby("city")
    .agg(
        refund_orders=("original_order_id", "nunique"),
        refunded_gmv=("refund_gmv", "sum")
    )
    .reset_index()
)

# Combine city summaries
city_summary = city_delivered.merge(
    city_refunds,
    on="city",
    how="left"
)

city_summary["refund_orders"] = (
    city_summary["refund_orders"].fillna(0)
)

city_summary["refunded_gmv"] = (
    city_summary["refunded_gmv"].fillna(0)
)

city_summary["refund_rate_pct"] = (
    city_summary["refunded_gmv"]
    .div(city_summary["delivered_gmv"].replace(0, pd.NA))
    .mul(100)
    .fillna(0)
)

city_summary["refund_order_rate_pct"] = (
    city_summary["refund_orders"]
    .div(city_summary["delivered_orders"].replace(0, pd.NA))
    .mul(100)
    .fillna(0)
)

# Display city table
display_city = city_summary.rename(
    columns={
        "city": "City",
        "delivered_orders": "Delivered Orders",
        "refund_orders": "Refund Orders",
        "delivered_gmv": "Delivered GMV",
        "refunded_gmv": "Refunded GMV",
        "refund_rate_pct": "GMV Refund Rate (%)",
        "refund_order_rate_pct": "Refund Order Rate (%)",
    }
)

st.dataframe(
    display_city.round(2),
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 15. CITY-WISE REFUND RATE CHART
# --------------------------------------------------

if not city_summary.empty:

    fig = px.bar(
        city_summary.sort_values(
            "refund_rate_pct",
            ascending=False
        ),
        x="city",
        y="refund_rate_pct",
        text_auto=".2f",
        title="Night GMV Refund Rate by City",
        labels={
            "city": "City",
            "refund_rate_pct": "GMV Refund Rate (%)"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# --------------------------------------------------
# 16. NIGHT REFUNDED GMV BY CITY
# --------------------------------------------------

st.subheader("4. Night Refunded GMV by City")

if not city_summary.empty:

    fig = px.bar(
        city_summary.sort_values(
            "refunded_gmv",
            ascending=False
        ),
        x="city",
        y="refunded_gmv",
        text_auto=".2s",
        title="Night Refunded GMV by City",
        labels={
            "city": "City",
            "refunded_gmv": "Refunded GMV (₹)"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# --------------------------------------------------
# 17. BUSINESS INSIGHTS
# --------------------------------------------------

st.subheader("5. Business Insights")

day_refund_rate = float(
    day_summary["refund_rate_pct"]
)

difference = (
    night_refund_rate - day_refund_rate
)

st.write(
    f"- Night GMV refund rate: **{night_refund_rate:.2f}%**."
)

st.write(
    f"- Day GMV refund rate: **{day_refund_rate:.2f}%**."
)

st.write(
    f"- Night vs Day difference: "
    f"**{difference:.2f} percentage points**."
)

if difference > 0:
    st.warning(
        "Night operations have a higher GMV refund rate. "
        "Investigate night delivery quality and refund reasons."
    )
elif difference < 0:
    st.success(
        "Night GMV refund rate is lower than the day rate."
    )
else:
    st.info(
        "Night and Day GMV refund rates are equal."
    )

# City with highest refund rate
if not city_summary.empty:

    highest_city = city_summary.loc[
        city_summary["refund_rate_pct"].idxmax()
    ]

    st.write(
        f"- Highest night GMV refund rate: "
        f"**{highest_city['city']} "
        f"({highest_city['refund_rate_pct']:.2f}%)**."
    )


# --------------------------------------------------
# 18. VIEW REFUND RECORDS
# --------------------------------------------------

with st.expander("View Night Refund Records"):

    if not night_refunds.empty:

        refund_columns = [
            "order_id",
            "original_order_id",
            "city",
            "order_created_at",
            "refund_gmv",
        ]

        st.dataframe(
            night_refunds[refund_columns],
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No matched night refund records found.")


# --------------------------------------------------
# 19. DATA VALIDATION
# --------------------------------------------------

st.divider()

st.subheader("6. Refund Data Validation")

matched_refund_rows = len(refunds)

unmatched_refund_rows = (
    len(refund_rows) - matched_refund_rows
)

v1, v2, v3 = st.columns(3)

v1.metric(
    "Matched Refund Rows",
    f"{matched_refund_rows:,}"
)

v2.metric(
    "Unmatched Refund Rows",
    f"{unmatched_refund_rows:,}"
)

v3.metric(
    "Cities Analyzed",
    f"{city_summary['city'].nunique():,}"
)

st.caption(
    "Refund records are matched to original delivered orders "
    "using original_order_id. Refund period and city are taken "
    "from the original order. Refund GMV is the absolute value "
    "of the GMV recorded on each matched refund row."
)

st.info(
    "Note: GMV refund rate = Refunded GMV / Delivered GMV × 100. "
    "Refund order rate = Unique refunded original orders / "
    "Delivered orders × 100."
)
