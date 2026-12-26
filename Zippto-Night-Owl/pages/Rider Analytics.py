
import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Zippto Rider Analytics",
    page_icon="🛵",
    layout="wide"
)

st.title("🛵 Zippto Rider Analytics")

st.caption(
    "Analyze registered rider distribution and night delivery "
    "workload across cities."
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
RIDERS_FILE = DATA_DIR / "riders_cleaned.csv"


# ==================================================
# 3. LOAD DATASETS
# ==================================================

@st.cache_data
def load_data(orders_path, riders_path):

    orders = pd.read_csv(orders_path)
    riders = pd.read_csv(riders_path)

    # Validate order columns
    required_order_columns = [
        "order_id",
        "created_at",
        "status",
        "city",
    ]

    missing_order_columns = [
        col for col in required_order_columns
        if col not in orders.columns
    ]

    if missing_order_columns:
        raise ValueError(
            f"Orders dataset missing columns: "
            f"{missing_order_columns}"
        )

    # Validate rider columns
    required_rider_columns = [
        "rider_id",
        "city",
    ]

    missing_rider_columns = [
        col for col in required_rider_columns
        if col not in riders.columns
    ]

    if missing_rider_columns:
        raise ValueError(
            f"Riders dataset missing columns: "
            f"{missing_rider_columns}"
        )

    # Clean order text columns
    for col in ["order_id", "status", "city"]:
        orders[col] = (
            orders[col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    orders["status"] = orders["status"].str.upper()

    # Parse timestamps directly.
    # orders_clean.csv timestamps are already in IST.
    orders["created_at_ist"] = pd.to_datetime(
        orders["created_at"],
        errors="coerce"
    )

    # Optional test-order filter
    if "is_test" in orders.columns:
        orders["is_test"] = (
            orders["is_test"]
            .fillna(False)
            .astype(str)
            .str.lower()
            .isin(["true", "1", "yes"])
        )
    else:
        orders["is_test"] = False

    # Clean rider information
    for col in ["rider_id", "city"]:
        riders[col] = (
            riders[col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    return orders, riders


if not ORDERS_FILE.exists():
    st.error(f"Orders file not found: {ORDERS_FILE}")
    st.stop()

if not RIDERS_FILE.exists():
    st.error(f"Riders file not found: {RIDERS_FILE}")
    st.stop()

try:
    orders, riders = load_data(
        str(ORDERS_FILE),
        str(RIDERS_FILE)
    )

except Exception as error:
    st.error(f"Data loading failed: {error}")
    st.stop()


# ==================================================
# 4. CLEAN AND FILTER ORDERS
# ==================================================

orders = orders[
    (~orders["is_test"]) &
    (orders["created_at_ist"].notna()) &
    (orders["order_id"].ne("")) &
    (orders["city"].ne(""))
].copy()

# Delivered orders only
delivered = orders[
    orders["status"] == "DELIVERED"
].copy()

# Filter from launch date
delivered = delivered[
    delivered["created_at_ist"] >= LAUNCH_DATE
].copy()

# Remove duplicate order IDs
duplicate_orders_removed = delivered.duplicated(
    subset=["order_id"]
).sum()

delivered = delivered.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()

if delivered.empty:
    st.warning(
        "No valid delivered orders found after the launch date."
    )
    st.stop()


# ==================================================
# 5. CLEAN RIDER DATA
# ==================================================

riders = riders[
    (riders["rider_id"].ne("")) &
    (riders["city"].ne(""))
].copy()

# One rider should be counted once per city
riders = riders.drop_duplicates(
    subset=["rider_id", "city"]
).copy()

if riders.empty:
    st.warning("No valid registered rider records found.")
    st.stop()


# ==================================================
# 6. DATE FILTER
# ==================================================

st.divider()
st.subheader("🔎 Analytics Filters")

min_date = delivered["created_at_ist"].min().date()
max_date = delivered["created_at_ist"].max().date()

selected_dates = st.date_input(
    "Select Night Delivery Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# Handle selected date range
if isinstance(selected_dates, (tuple, list)):

    if len(selected_dates) == 2:
        start_date = pd.Timestamp(selected_dates[0])
        end_date = (
            pd.Timestamp(selected_dates[1])
            + pd.Timedelta(days=1)
        )

    elif len(selected_dates) == 1:
        start_date = pd.Timestamp(selected_dates[0])
        end_date = start_date + pd.Timedelta(days=1)

    else:
        st.warning("Please select a valid date range.")
        st.stop()

else:
    start_date = pd.Timestamp(selected_dates)
    end_date = start_date + pd.Timedelta(days=1)


# ==================================================
# 7. DUCKDB CONNECTION
# ==================================================

con = duckdb.connect(":memory:")

try:

    con.register("orders_df", delivered)
    con.register("riders_df", riders)

    # Timestamps are already in IST.
    con.execute("""
        CREATE VIEW parsed_orders AS
        SELECT
            *,
            TRY_CAST(created_at_ist AS TIMESTAMP) AS ist_time
        FROM orders_df
    """)

    # Registered riders by city
    rider_city = con.execute("""
        SELECT
            city,
            COUNT(DISTINCT rider_id) AS total_riders
        FROM riders_df
        GROUP BY city
        ORDER BY total_riders DESC
    """).df()

    # Night delivered orders by city
    # Night = 00:00 to 03:59 IST
    night_orders = con.execute("""
        SELECT
            city,
            COUNT(DISTINCT order_id) AS night_delivered_orders,
            COUNT(DISTINCT rider_id) AS assigned_riders
        FROM parsed_orders
        WHERE ist_time >= CAST(? AS TIMESTAMP)
          AND ist_time < CAST(? AS TIMESTAMP)
          AND EXTRACT(HOUR FROM ist_time) >= 0
          AND EXTRACT(HOUR FROM ist_time) < 4
        GROUP BY city
    """, [start_date, end_date]).df()

finally:
    con.close()


# ==================================================
# 8. COMBINE RIDER AND ORDER DATA
# ==================================================

# Outer merge ensures cities with night orders but no
# registered rider records are not silently excluded.
rider_performance = rider_city.merge(
    night_orders,
    on="city",
    how="outer"
)

rider_performance["total_riders"] = (
    rider_performance["total_riders"].fillna(0).astype(int)
)

rider_performance["night_delivered_orders"] = (
    rider_performance["night_delivered_orders"]
    .fillna(0)
    .astype(int)
)

rider_performance["assigned_riders"] = (
    rider_performance["assigned_riders"]
    .fillna(0)
    .astype(int)
)

# Avoid division by zero
rider_performance["orders_per_registered_rider"] = (
    rider_performance["night_delivered_orders"]
    .div(
        rider_performance["total_riders"].replace(0, pd.NA)
    )
)

rider_performance["orders_per_registered_rider"] = (
    rider_performance["orders_per_registered_rider"].round(2)
)

rider_performance = rider_performance.sort_values(
    "night_delivered_orders",
    ascending=False
).reset_index(drop=True)


# ==================================================
# 9. KPI CALCULATIONS
# ==================================================

total_riders = int(
    riders["rider_id"].nunique()
)

total_night_orders = int(
    night_orders["night_delivered_orders"].sum()
)

city_count = int(
    rider_performance["city"].nunique()
)

cities_with_night_orders = int(
    (rider_performance["night_delivered_orders"] > 0).sum()
)

average_orders_per_rider = (
    total_night_orders / total_riders
    if total_riders > 0 else 0
)


# ==================================================
# 10. DISPLAY RIDER KPIs
# ==================================================

st.header("📊 Rider KPIs")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Registered Riders",
    f"{total_riders:,}"
)

col2.metric(
    "Night Delivered Orders",
    f"{total_night_orders:,}"
)

col3.metric(
    "Cities Covered",
    f"{city_count:,}"
)

col4.metric(
    "Orders per Registered Rider",
    f"{average_orders_per_rider:.2f}"
)

st.caption(
    f"Selected period: {start_date.date()} to "
    f"{(end_date - pd.Timedelta(days=1)).date()}"
)


# ==================================================
# 11. RIDER DISTRIBUTION BY CITY
# ==================================================

st.divider()
st.subheader("📍 Rider Distribution by City")

rider_city_chart = rider_city.sort_values(
    "total_riders",
    ascending=False
)

fig_riders = px.bar(
    rider_city_chart,
    x="city",
    y="total_riders",
    text="total_riders",
    title="Registered Riders by City",
    labels={
        "city": "City",
        "total_riders": "Registered Riders"
    }
)

st.plotly_chart(
    fig_riders,
    use_container_width=True
)


# ==================================================
# 12. NIGHT ORDERS BY CITY
# ==================================================

st.subheader("🌙 Night Delivered Orders by City")

night_orders_chart = night_orders.sort_values(
    "night_delivered_orders",
    ascending=False
)

if not night_orders_chart.empty:

    fig_orders = px.bar(
        night_orders_chart,
        x="city",
        y="night_delivered_orders",
        text="night_delivered_orders",
        title="Night Order Volume by City",
        labels={
            "city": "City",
            "night_delivered_orders": "Night Orders"
        }
    )

    st.plotly_chart(
        fig_orders,
        use_container_width=True
    )

else:
    st.info("No night delivered orders in this date range.")


# ==================================================
# 13. NIGHT ORDERS PER REGISTERED RIDER
# ==================================================

st.divider()
st.subheader("⚖️ Night Orders per Registered Rider")

workload_data = rider_performance.dropna(
    subset=["orders_per_registered_rider"]
).copy()

if not workload_data.empty:

    fig_workload = px.bar(
        workload_data.sort_values(
            "orders_per_registered_rider",
            ascending=False
        ),
        x="city",
        y="orders_per_registered_rider",
        text="orders_per_registered_rider",
        title="Night Orders per Registered Rider by City",
        labels={
            "city": "City",
            "orders_per_registered_rider": "Orders per Registered Rider"
        }
    )

    st.plotly_chart(
        fig_workload,
        use_container_width=True
    )

else:
    st.info(
        "Workload ratio cannot be calculated because no "
        "registered riders are available for the selected cities."
    )


# ==================================================
# 14. RIDER PERFORMANCE TABLE
# ==================================================

st.subheader("📋 City-wise Rider Summary")

display_summary = rider_performance.rename(
    columns={
        "city": "City",
        "total_riders": "Registered Riders",
        "night_delivered_orders": "Night Delivered Orders",
        "assigned_riders": "Riders Assigned to Night Orders",
        "orders_per_registered_rider": "Orders per Registered Rider"
    }
)

st.dataframe(
    display_summary.round(2),
    use_container_width=True,
    hide_index=True
)


# ==================================================
# 15. BUSINESS INSIGHTS
# ==================================================

st.divider()
st.subheader("💡 Business Insights")

if not workload_data.empty:

    highest = workload_data.loc[
        workload_data["orders_per_registered_rider"].idxmax()
    ]

    st.info(
        f"**{highest['city']}** has the highest night orders "
        f"per registered rider: "
        f"**{highest['orders_per_registered_rider']:.2f}**."
    )

    lowest = workload_data.loc[
        workload_data["orders_per_registered_rider"].idxmin()
    ]

    st.write(
        f"- Lowest orders per registered rider: "
        f"**{lowest['city']} "
        f"({lowest['orders_per_registered_rider']:.2f})**."
    )

else:
    st.info("No workload insights available for this selection.")

if total_night_orders > 0:

    busiest_city = night_orders.loc[
        night_orders["night_delivered_orders"].idxmax()
    ]

    st.write(
        f"- Highest night order volume: "
        f"**{busiest_city['city']} "
        f"({int(busiest_city['night_delivered_orders']):,} orders)**."
    )


# ==================================================
# 16. DATA VALIDATION
# ==================================================

st.divider()
st.subheader("🔍 Data Validation")

v1, v2, v3, v4 = st.columns(4)

v1.metric(
    "Valid Rider Records",
    f"{len(riders):,}"
)

v2.metric(
    "Valid Delivered Orders",
    f"{len(delivered):,}"
)

v3.metric(
    "Duplicate Delivered Orders Removed",
    f"{duplicate_orders_removed:,}"
)

v4.metric(
    "Cities with Night Orders",
    f"{cities_with_night_orders:,}"
)

st.caption(
    "Night period is defined as 00:00–03:59 IST. "
    "Night order counts use distinct delivered order IDs. "
    "The workload ratio divides night orders by all registered "
    "riders in each city, not only riders who worked the night shift."
)

st.warning(
    "This is an indicative workload ratio, not actual rider "
    "productivity. Rider shift schedules, working hours, and "
    "availability are not included in the supplied data."
)
