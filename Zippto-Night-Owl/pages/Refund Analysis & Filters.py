
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Refund Analysis & Filters",
    page_icon="💸",
    layout="wide"
)

st.title("💸 Refund Analysis & Filters")

st.caption(
    "Analyze refund amounts, refund rates, and city-wise "
    "refund performance across Night and Day operations."
)

LAUNCH_DATE = pd.Timestamp("2026-09-28")


# ==================================================
# 2. FIND DATA FOLDER
# ==================================================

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


# ==================================================
# 3. LOAD DATA
# ==================================================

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

    # Clean text columns
    for col in ["order_id", "status", "city"]:
        df[col] = (
            df[col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    df["status"] = df["status"].str.upper()

    # Convert GMV
    df["gmv"] = pd.to_numeric(
        df["gmv"],
        errors="coerce"
    )

    # Clean timestamps.
    # Cleaned timestamps are already in IST.
    df["created_at_ist"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    # Optional test-order column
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

    # Refund identification
    if "is_refund" in df.columns:
        df["is_refund"] = (
            df["is_refund"]
            .fillna(False)
            .astype(str)
            .str.lower()
            .isin(["true", "1", "yes"])
        )
    else:
        # Fallback if is_refund is unavailable
        df["is_refund"] = (
            df["order_id"].str.endswith("-R")
        )

    # Original order ID
    if "original_order_id" not in df.columns:
        df["original_order_id"] = ""

    df["original_order_id"] = (
        df["original_order_id"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Fallback to -R suffix where original_order_id is missing
    fallback_mask = (
        df["is_refund"] &
        df["original_order_id"].eq("") &
        df["order_id"].str.endswith("-R")
    )

    df.loc[
        fallback_mask,
        "original_order_id"
    ] = df.loc[
        fallback_mask,
        "order_id"
    ].str[:-2]

    return df


if not ORDERS_FILE.exists():
    st.error(
        f"orders_clean.csv not found: {ORDERS_FILE}"
    )
    st.stop()

try:
    orders = load_data(str(ORDERS_FILE))
except Exception as error:
    st.error(f"Unable to load data: {error}")
    st.stop()


# ==================================================
# 4. REMOVE TEST ORDERS
# ==================================================

orders = orders[
    ~orders["is_test"]
].copy()


# ==================================================
# 5. SEPARATE DELIVERED ORDERS AND REFUNDS
# ==================================================

# Original delivered orders
delivered = orders[
    (orders["status"] == "DELIVERED") &
    (~orders["is_refund"]) &
    (orders["created_at_ist"].notna()) &
    (orders["order_id"].ne(""))
].copy()

# Remove duplicate original order IDs
duplicate_delivered_count = delivered.duplicated(
    subset=["order_id"]
).sum()

delivered = delivered.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()

# Filter original delivered orders since launch
delivered = delivered[
    delivered["created_at_ist"] >= LAUNCH_DATE
].copy()

if delivered.empty:
    st.warning(
        "No delivered orders found after the launch date."
    )
    st.stop()

# Original order ID
delivered["original_order_id"] = delivered["order_id"]

# Identify refund records
refund_rows = orders[
    orders["is_refund"]
].copy()

# Keep refund rows with an original order ID
refund_rows = refund_rows[
    refund_rows["original_order_id"].ne("")
].copy()


# ==================================================
# 6. MATCH REFUNDS TO ORIGINAL ORDERS
# ==================================================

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

# Match each refund to its original delivered order
refunds = refund_rows.merge(
    original_details,
    on="original_order_id",
    how="inner",
    validate="many_to_one"
)

# Use original order's city and date
refunds["city"] = refunds["original_city"]

refunds["order_created_at"] = (
    refunds["original_created_at"]
)

# Refund amount displayed as positive
refunds["refund_gmv"] = (
    refunds["gmv"].abs().fillna(0)
)


# ==================================================
# 7. CLASSIFY NIGHT AND DAY
# ==================================================

delivered["hour"] = (
    delivered["created_at_ist"].dt.hour
)

delivered["period"] = "Day"

delivered.loc[
    delivered["hour"].between(0, 3),
    "period"
] = "Night"

# Refund classification based on original order time
refunds["hour"] = (
    refunds["order_created_at"].dt.hour
)

refunds["period"] = "Day"

refunds.loc[
    refunds["hour"].between(0, 3),
    "period"
] = "Night"

delivered["delivered_gmv"] = (
    delivered["gmv"].fillna(0)
)


# ==================================================
# 8. INTERACTIVE FILTERS
# ==================================================

st.divider()
st.subheader("🔎 Refund Analysis Filters")

filter_col1, filter_col2, filter_col3 = st.columns(3)

# City filter
available_cities = sorted(
    delivered["city"]
    .replace("", pd.NA)
    .dropna()
    .unique()
    .tolist()
)

with filter_col1:
    selected_city = st.selectbox(
        "Select City",
        ["All Cities"] + available_cities
    )

# Period filter
with filter_col2:
    selected_period = st.selectbox(
        "Select Period",
        ["All", "Night", "Day"]
    )

# Date filter
min_date = delivered["created_at_ist"].min().date()
max_date = delivered["created_at_ist"].max().date()

with filter_col3:
    selected_dates = st.date_input(
        "Select Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )


# ==================================================
# 9. APPLY FILTERS
# ==================================================

filtered_delivered = delivered.copy()
filtered_refunds = refunds.copy()

# City filter
if selected_city != "All Cities":

    filtered_delivered = filtered_delivered[
        filtered_delivered["city"] == selected_city
    ]

    filtered_refunds = filtered_refunds[
        filtered_refunds["city"] == selected_city
    ]

# Period filter
if selected_period != "All":

    filtered_delivered = filtered_delivered[
        filtered_delivered["period"] == selected_period
    ]

    filtered_refunds = filtered_refunds[
        filtered_refunds["period"] == selected_period
    ]

# Date filter
if isinstance(selected_dates, (tuple, list)):

    if len(selected_dates) == 2:

        start_date = pd.Timestamp(selected_dates[0])

        end_date = (
            pd.Timestamp(selected_dates[1])
            + pd.Timedelta(days=1)
        )

    elif len(selected_dates) == 1:

        start_date = pd.Timestamp(selected_dates[0])

        end_date = (
            start_date + pd.Timedelta(days=1)
        )

    else:
        start_date = None
        end_date = None

else:

    start_date = pd.Timestamp(selected_dates)

    end_date = (
        start_date + pd.Timedelta(days=1)
    )

if start_date is not None:

    filtered_delivered = filtered_delivered[
        (filtered_delivered["created_at_ist"] >= start_date) &
        (filtered_delivered["created_at_ist"] < end_date)
    ]

    # Refunds are filtered using original order date
    filtered_refunds = filtered_refunds[
        (filtered_refunds["order_created_at"] >= start_date) &
        (filtered_refunds["order_created_at"] < end_date)
    ]


# ==================================================
# 10. FILTERED KPI METRICS
# ==================================================

total_delivered = (
    filtered_delivered["order_id"].nunique()
)

total_delivered_gmv = (
    filtered_delivered["delivered_gmv"].sum()
)

total_refund_gmv = (
    filtered_refunds["refund_gmv"].sum()
)

total_refund_orders = (
    filtered_refunds["original_order_id"].nunique()
)

refund_rate = (
    total_refund_gmv / total_delivered_gmv * 100
    if total_delivered_gmv > 0 else 0
)

refund_order_rate = (
    total_refund_orders / total_delivered * 100
    if total_delivered > 0 else 0
)


# ==================================================
# 11. DISPLAY FILTERED KPIs
# ==================================================

st.subheader("📊 Filtered Refund KPIs")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Delivered Orders",
    f"{total_delivered:,}"
)

c2.metric(
    "Refund Orders",
    f"{total_refund_orders:,}"
)

c3.metric(
    "Refunded GMV",
    f"₹{total_refund_gmv:,.2f}"
)

c4.metric(
    "GMV Refund Rate",
    f"{refund_rate:.2f}%"
)

st.caption(
    f"Refund Order Rate: {refund_order_rate:.2f}%"
)

st.divider()


# ==================================================
# 12. PERIOD-WISE REFUND SUMMARY
# ==================================================

st.subheader("1. Refund Summary by Period")

period_delivered = (
    filtered_delivered.groupby("period")
    .agg(
        delivered_orders=("order_id", "nunique"),
        delivered_gmv=("delivered_gmv", "sum")
    )
)

period_refunds = (
    filtered_refunds.groupby("period")
    .agg(
        refund_orders=("original_order_id", "nunique"),
        refunded_gmv=("refund_gmv", "sum")
    )
)

# Always display Night and Day
filtered_summary = (
    period_delivered
    .join(period_refunds, how="outer")
    .reindex(["Night", "Day"])
    .fillna(0)
    .reset_index(names="period")
)

filtered_summary["refund_rate_pct"] = (
    filtered_summary["refunded_gmv"]
    .div(
        filtered_summary["delivered_gmv"].replace(0, pd.NA)
    )
    .mul(100)
    .fillna(0)
)

filtered_summary["refund_order_rate_pct"] = (
    filtered_summary["refund_orders"]
    .div(
        filtered_summary["delivered_orders"].replace(0, pd.NA)
    )
    .mul(100)
    .fillna(0)
)

display_summary = filtered_summary.rename(
    columns={
        "period": "Period",
        "delivered_orders": "Delivered Orders",
        "refund_orders": "Refund Orders",
        "delivered_gmv": "Delivered GMV",
        "refunded_gmv": "Refunded GMV",
        "refund_rate_pct": "GMV Refund Rate (%)",
        "refund_order_rate_pct": "Refund Order Rate (%)",
    }
)

st.dataframe(
    display_summary.round(2),
    use_container_width=True,
    hide_index=True
)


# ==================================================
# 13. NIGHT VS DAY REFUND RATE CHART
# ==================================================

fig = px.bar(
    filtered_summary,
    x="period",
    y="refund_rate_pct",
    color="period",
    text_auto=".2f",
    title="GMV Refund Rate by Period",
    labels={
        "period": "Period",
        "refund_rate_pct": "Refund Rate (%)"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# ==================================================
# 14. CITY-WISE REFUND ANALYSIS
# ==================================================

st.subheader("2. City-Wise Refund Analysis")

city_delivered = (
    filtered_delivered.groupby("city")
    .agg(
        delivered_orders=("order_id", "nunique"),
        delivered_gmv=("delivered_gmv", "sum")
    )
)

city_refunds = (
    filtered_refunds.groupby("city")
    .agg(
        refund_orders=("original_order_id", "nunique"),
        refunded_gmv=("refund_gmv", "sum")
    )
)

filtered_city_summary = (
    city_delivered
    .join(city_refunds, how="left")
    .fillna(0)
    .reset_index()
)

filtered_city_summary["refund_rate_pct"] = (
    filtered_city_summary["refunded_gmv"]
    .div(
        filtered_city_summary["delivered_gmv"].replace(0, pd.NA)
    )
    .mul(100)
    .fillna(0)
)

filtered_city_summary["refund_order_rate_pct"] = (
    filtered_city_summary["refund_orders"]
    .div(
        filtered_city_summary["delivered_orders"].replace(0, pd.NA)
    )
    .mul(100)
    .fillna(0)
)

display_city_summary = filtered_city_summary.rename(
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
    display_city_summary.round(2),
    use_container_width=True,
    hide_index=True
)


# ==================================================
# 15. CITY-WISE REFUND RATE CHART
# ==================================================

if not filtered_city_summary.empty:

    fig = px.bar(
        filtered_city_summary.sort_values(
            "refund_rate_pct",
            ascending=False
        ),
        x="city",
        y="refund_rate_pct",
        text_auto=".2f",
        title="GMV Refund Rate by City",
        labels={
            "city": "City",
            "refund_rate_pct": "Refund Rate (%)"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

else:
    st.info("No city-wise records available for the selected filters.")


# ==================================================
# 16. REFUNDED GMV BY CITY
# ==================================================

st.subheader("3. Refunded GMV by City")

if not filtered_city_summary.empty:

    fig = px.bar(
        filtered_city_summary.sort_values(
            "refunded_gmv",
            ascending=False
        ),
        x="city",
        y="refunded_gmv",
        text_auto=".2s",
        title="Refunded GMV by City",
        labels={
            "city": "City",
            "refunded_gmv": "Refunded GMV (₹)"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# ==================================================
# 17. BUSINESS INSIGHTS
# ==================================================

st.subheader("4. Business Insights")

st.write(
    f"- Selected city: **{selected_city}**."
)

st.write(
    f"- Selected period: **{selected_period}**."
)

st.write(
    f"- Delivered orders: **{total_delivered:,}**."
)

st.write(
    f"- Refunded GMV: **₹{total_refund_gmv:,.2f}**."
)

st.write(
    f"- GMV refund rate: **{refund_rate:.2f}%**."
)

st.write(
    f"- Refund order rate: **{refund_order_rate:.2f}%**."
)

# Compare Night vs Day only when All periods are selected
if selected_period == "All":

    night_rate = filtered_summary.loc[
        filtered_summary["period"] == "Night",
        "refund_rate_pct"
    ].iloc[0]

    day_rate = filtered_summary.loc[
        filtered_summary["period"] == "Day",
        "refund_rate_pct"
    ].iloc[0]

    difference = night_rate - day_rate

    st.write(
        f"- Night GMV refund rate: **{night_rate:.2f}%**."
    )

    st.write(
        f"- Day GMV refund rate: **{day_rate:.2f}%**."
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

# Highest refund-rate city
if not filtered_city_summary.empty:

    highest_city = filtered_city_summary.loc[
        filtered_city_summary["refund_rate_pct"].idxmax()
    ]

    st.write(
        f"- Highest refund-rate city: "
        f"**{highest_city['city']} "
        f"({highest_city['refund_rate_pct']:.2f}%)**."
    )


# ==================================================
# 18. FILTERED REFUND RECORDS
# ==================================================

with st.expander("View Filtered Refund Records"):

    if not filtered_refunds.empty:

        st.dataframe(
            filtered_refunds[
                [
                    "order_id",
                    "original_order_id",
                    "city",
                    "order_created_at",
                    "refund_gmv",
                    "period"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info(
            "No matched refund records for the selected filters."
        )


# ==================================================
# 19. DATA VALIDATION
# ==================================================

st.divider()

st.subheader("5. Refund Data Validation")

matched_refund_rows = len(refunds)

unmatched_refund_rows = (
    len(refund_rows) - matched_refund_rows
)

v1, v2, v3, v4 = st.columns(4)

v1.metric(
    "Matched Refund Rows",
    f"{matched_refund_rows:,}"
)

v2.metric(
    "Unmatched Refund Rows",
    f"{unmatched_refund_rows:,}"
)

v3.metric(
    "Cities in Current View",
    f"{filtered_city_summary['city'].nunique():,}"
)

v4.metric(
    "Duplicate Delivered Rows Removed",
    f"{duplicate_delivered_count:,}"
)

st.caption(
    "Refund rows are matched using original_order_id. "
    "Refund city and period are taken from the original delivered order. "
    "Refund GMV is calculated as the absolute value of the refund row's GMV."
)

st.info(
    "GMV Refund Rate = Refunded GMV / Delivered GMV × 100. "
    "Refund Order Rate = Unique refunded original orders / "
    "Delivered orders × 100."
)
