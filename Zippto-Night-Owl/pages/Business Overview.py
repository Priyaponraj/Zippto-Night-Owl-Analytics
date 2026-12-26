import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Business Overview",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Analytics")
st.caption("Business Performance Overview | Since 28 September 2026")

LAUNCH_DATE = "2026-09-28"
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4

# This file is expected to be inside a pages/ folder.
# The fallback also supports running it from the project root.
CURRENT_DIR = Path(__file__).resolve().parent
DATA_DIR_CANDIDATES = [
    CURRENT_DIR.parent / "data" / "cleaned",
    CURRENT_DIR / "data" / "cleaned",
]

DATA_DIR = next(
    (path for path in DATA_DIR_CANDIDATES if (path / "orders_clean.csv").exists()),
    DATA_DIR_CANDIDATES[0]
)

ORDERS_FILE = DATA_DIR / "orders_clean.csv"


# --------------------------------------------------
# 2. LOAD CLEANED ORDERS
# --------------------------------------------------

@st.cache_data
def load_orders(file_path: str) -> pd.DataFrame:
    df = pd.read_csv(file_path)

    required_columns = {
        "order_id",
        "customer_id",
        "city",
        "created_at",
        "status",
        "gmv",
    }

    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        raise ValueError(
            "orders_clean.csv is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    # The supplied cleaned file already contains IST timestamps.
    # Do NOT convert from UTC again.
    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    df["gmv"] = pd.to_numeric(df["gmv"], errors="coerce")

    return df


try:
    if not ORDERS_FILE.exists():
        raise FileNotFoundError(
            f"Could not find {ORDERS_FILE}. "
            "Check the location of your data/cleaned folder."
        )

    orders = load_orders(str(ORDERS_FILE))

except Exception as e:
    st.error(f"Unable to load orders_clean.csv: {e}")
    st.stop()


# --------------------------------------------------
# 3. DUCKDB CONNECTION AND VIEWS
# --------------------------------------------------

con = duckdb.connect(":memory:")
con.register("orders_df", orders)

con.execute("""
CREATE VIEW parsed_orders AS
SELECT
    *,
    TRY_CAST(created_at AS TIMESTAMP) AS ist_time,
    UPPER(TRIM(CAST(status AS VARCHAR))) AS clean_status
FROM orders_df
""")

# All delivered records, including records with invalid timestamps.
# This view is useful for validation.
con.execute("""
CREATE VIEW all_delivered_orders AS
SELECT *
FROM parsed_orders
WHERE clean_status = 'DELIVERED'
""")

# Valid delivered records since launch.
con.execute(f"""
CREATE VIEW delivered_since_launch AS
SELECT *
FROM all_delivered_orders
WHERE ist_time IS NOT NULL
  AND ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
""")

# --------------------------------------------------
# 4. TIMESTAMP VALIDATION
# --------------------------------------------------

st.divider()
st.subheader("🕒 Timestamp Validation")

timestamp_check = con.execute(f"""
SELECT
    COUNT(*) AS total_delivered_orders,

    COUNT(*) FILTER (
        WHERE ist_time IS NULL
    ) AS invalid_timestamps,

    COUNT(*) FILTER (
        WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
    ) AS since_launch_orders,

    COUNT(*) FILTER (
        WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
          AND EXTRACT(HOUR FROM ist_time) >= {NIGHT_START_HOUR}
          AND EXTRACT(HOUR FROM ist_time) < {NIGHT_END_HOUR}
    ) AS night_orders,

    COUNT(*) FILTER (
        WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
          AND EXTRACT(HOUR FROM ist_time) >= {NIGHT_END_HOUR}
    ) AS day_orders

FROM all_delivered_orders
""").df()

st.dataframe(
    timestamp_check,
    use_container_width="stretch",
    hide_index=True
)


# --------------------------------------------------
# 5. MAIN BUSINESS KPIs
# --------------------------------------------------

summary = con.execute(f"""
SELECT
    COUNT(*) AS total_delivered_orders,

    COUNT(*) FILTER (
        WHERE EXTRACT(HOUR FROM ist_time) >= {NIGHT_START_HOUR}
          AND EXTRACT(HOUR FROM ist_time) < {NIGHT_END_HOUR}
    ) AS night_orders,

    COUNT(*) FILTER (
        WHERE EXTRACT(HOUR FROM ist_time) >= {NIGHT_END_HOUR}
    ) AS day_orders,

    COUNT(DISTINCT customer_id) AS total_customers,

    ROUND(SUM(gmv), 2) AS total_gmv,

    ROUND(AVG(gmv), 2) AS average_order_value

FROM delivered_since_launch
""").df()


# --------------------------------------------------
# 6. NIGHT CUSTOMER REPEAT RATE
# --------------------------------------------------

repeat = con.execute(f"""
WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count
    FROM delivered_since_launch
    WHERE EXTRACT(HOUR FROM ist_time) >= {NIGHT_START_HOUR}
      AND EXTRACT(HOUR FROM ist_time) < {NIGHT_END_HOUR}
      AND customer_id IS NOT NULL
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS night_customers,

    COUNT(*) FILTER (
        WHERE order_count >= 2
    ) AS repeat_customers,

    COUNT(*) FILTER (
        WHERE order_count = 1
    ) AS single_order_customers

FROM customer_orders
""").df()


# --------------------------------------------------
# 7. EXTRACT KPI VALUES SAFELY
# --------------------------------------------------

s = summary.iloc[0]
r = repeat.iloc[0]

total_orders = int(s["total_delivered_orders"] or 0)
night_orders = int(s["night_orders"] or 0)
day_orders = int(s["day_orders"] or 0)
total_customers = int(s["total_customers"] or 0)

total_gmv = float(s["total_gmv"]) if pd.notna(s["total_gmv"]) else 0.0
average_order_value = (
    float(s["average_order_value"])
    if pd.notna(s["average_order_value"])
    else 0.0
)

night_customers = int(r["night_customers"] or 0)
repeat_customers = int(r["repeat_customers"] or 0)
single_order_customers = int(r["single_order_customers"] or 0)

night_share = (
    night_orders / total_orders * 100
    if total_orders else 0.0
)

repeat_rate = (
    repeat_customers / night_customers * 100
    if night_customers else 0.0
)


# --------------------------------------------------
# 8. MAIN KPI DISPLAY
# --------------------------------------------------

st.divider()
st.header("📊 Business Performance")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Delivered Orders", f"{total_orders:,}")
col2.metric("Night Orders", f"{night_orders:,}")
col3.metric("Night Order Share", f"{night_share:.2f}%")
col4.metric("Total Customers", f"{total_customers:,}")

col5, col6, col7, col8 = st.columns(4)

col5.metric("Total GMV", f"₹{total_gmv:,.2f}")
col6.metric("Average Order Value", f"₹{average_order_value:,.2f}")
col7.metric("Night Customers", f"{night_customers:,}")
col8.metric("Repeat Customer Rate", f"{repeat_rate:.2f}%")


# --------------------------------------------------
# 9. NIGHT VS DAY CHART
# --------------------------------------------------

st.divider()
st.subheader("🌙 Night vs Day Orders")

period_data = pd.DataFrame({
    "Period": ["Night", "Day"],
    "Orders": [night_orders, day_orders]
})

fig_period = px.pie(
    period_data,
    names="Period",
    values="Orders",
    hole=0.45,
    title="Delivered Order Distribution",
    color="Period"
)

st.plotly_chart(fig_period, use_container_width="stretch")


# --------------------------------------------------
# 10. CITY-WISE NIGHT ORDERS
# --------------------------------------------------

st.divider()
st.subheader("🏙️ Night Orders by City")

city_data = con.execute(f"""
SELECT
    COALESCE(NULLIF(TRIM(city), ''), 'Unknown') AS city,
    COUNT(*) AS night_orders,
    ROUND(SUM(gmv), 2) AS night_gmv,
    ROUND(AVG(gmv), 2) AS average_order_value

FROM delivered_since_launch

WHERE EXTRACT(HOUR FROM ist_time) >= {NIGHT_START_HOUR}
  AND EXTRACT(HOUR FROM ist_time) < {NIGHT_END_HOUR}

GROUP BY 1
ORDER BY night_orders DESC
""").df()

st.dataframe(city_data, use_container_width=True, hide_index=True)

fig_city = px.bar(
    city_data,
    x="city",
    y="night_orders",
    text="night_orders",
    title="Night Delivered Orders by City",
    labels={
        "city": "City",
        "night_orders": "Night Orders"
    }
)

st.plotly_chart(fig_city, use_container_width=True)


# --------------------------------------------------
# 11. CUSTOMER REPEAT ANALYSIS
# --------------------------------------------------

st.divider()
st.subheader("👥 Night Customer Behavior")

customer_data = pd.DataFrame({
    "Customer Type": [
        "Repeat Customers",
        "Single-Order Customers"
    ],
    "Customers": [
        repeat_customers,
        single_order_customers
    ]
})

fig_customer = px.pie(
    customer_data,
    names="Customer Type",
    values="Customers",
    hole=0.45,
    title="Night Customer Repeat Distribution"
)

st.plotly_chart(fig_customer, use_container_width=True)

st.dataframe(
    repeat.rename(columns={
        "night_customers": "Night Customers",
        "repeat_customers": "Repeat Customers",
        "single_order_customers": "Single-Order Customers"
    }),
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 12. BUSINESS INSIGHTS
# --------------------------------------------------

st.divider()
st.header("💡 Key Business Insights")

if not city_data.empty:
    top_city = city_data.iloc[0]
    st.info(
        f"🏙️ {top_city['city']} has the highest night order "
        f"volume with {int(top_city['night_orders']):,} orders."
    )

st.write(
    f"🌙 Night operations contribute {night_share:.2f}% "
    "of delivered orders since launch."
)

st.write(
    f"👥 {repeat_rate:.2f}% of night customers placed "
    "at least two night orders."
)

st.write(
    f"🔁 {repeat_customers:,} customers are repeat "
    "night-time customers."
)


# --------------------------------------------------
# 13. VALIDATION SUMMARY
# --------------------------------------------------

st.divider()
st.subheader("✅ Business KPI Validation")

validation_total = night_orders + day_orders

validation_col1, validation_col2, validation_col3 = st.columns(3)

validation_col1.metric("Night Orders", f"{night_orders:,}")
validation_col2.metric("Day Orders", f"{day_orders:,}")
validation_col3.metric("Night + Day", f"{validation_total:,}")

if validation_total == total_orders:
    st.success(
        "Validation Passed: Night orders + Day orders "
        "equal total delivered orders since launch."
    )
else:
    st.error(
        "Validation Failed: Night and Day order totals "
        "do not match total delivered orders."
    )

st.caption(
    "All business metrics use delivered orders since "
    "28 September 2026. Timestamps in orders_clean.csv "
    "are treated as IST. Night is defined as 00:00–03:59 IST."
)


# --------------------------------------------------
# 14. CLOSE CONNECTION
# --------------------------------------------------

con.close()
