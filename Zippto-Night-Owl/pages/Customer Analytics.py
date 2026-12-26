
import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.title("👥 Zippto Customer Analytics")
st.caption("Night Customer Behaviour and Repeat Purchase Analysis")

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
            f"Orders file not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    required_columns = {
        "order_id",
        "customer_id",
        "created_at",
        "status"
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing columns: {sorted(missing_columns)}"
        )

    return df


try:
    orders = load_orders(DATA_DIR / "orders_clean.csv")

    st.success("Customer analytics data loaded successfully!")

except Exception as e:
    st.error(f"Unable to load orders: {e}")
    st.stop()


# --------------------------------------------------
# 4. DUCKDB CONNECTION
# --------------------------------------------------

con = duckdb.connect(":memory:")

con.register("orders_df", orders)


# --------------------------------------------------
# 5. PARSE CLEANED ORDERS
# --------------------------------------------------
# created_at is already in IST.
# Do not apply another UTC-to-IST conversion.

con.execute("""
CREATE VIEW parsed_orders AS
SELECT
    *,
    TRY_CAST(created_at AS TIMESTAMP) AS ist_time,
    UPPER(TRIM(CAST(status AS VARCHAR))) AS clean_status
FROM orders_df
""")


# --------------------------------------------------
# 6. FILTER NIGHT DELIVERED ORDERS
# --------------------------------------------------

con.execute(f"""
CREATE VIEW night_orders AS
SELECT *
FROM parsed_orders
WHERE clean_status = 'DELIVERED'
  AND ist_time IS NOT NULL
  AND ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
  AND EXTRACT(HOUR FROM ist_time) >= 0
  AND EXTRACT(HOUR FROM ist_time) < 4
  AND customer_id IS NOT NULL
""")


# --------------------------------------------------
# 7. CUSTOMER REPEAT ANALYSIS
# --------------------------------------------------

customer_data = con.execute("""
SELECT
    customer_id,
    COUNT(DISTINCT order_id) AS night_orders,
    MIN(ist_time) AS first_night_order,
    MAX(ist_time) AS last_night_order
FROM night_orders
GROUP BY customer_id
ORDER BY night_orders DESC
""").df()


# --------------------------------------------------
# 8. HANDLE EMPTY DATA
# --------------------------------------------------

if customer_data.empty:

    st.warning(
        "No night customer records found after the launch date."
    )

    con.close()
    st.stop()


# --------------------------------------------------
# 9. KPI CALCULATIONS
# --------------------------------------------------

total_customers = len(customer_data)

total_night_orders = int(
    customer_data["night_orders"].sum()
)

repeat_customers = int(
    (customer_data["night_orders"] >= 2).sum()
)

single_order_customers = int(
    (customer_data["night_orders"] == 1).sum()
)

repeat_rate = (
    repeat_customers / total_customers * 100
    if total_customers > 0 else 0
)

average_orders_per_customer = (
    total_night_orders / total_customers
    if total_customers > 0 else 0
)


# --------------------------------------------------
# 10. KPI DISPLAY
# --------------------------------------------------

st.header("📊 Customer KPIs")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Night Customers",
    f"{total_customers:,}"
)

col2.metric(
    "Repeat Customers",
    f"{repeat_customers:,}"
)

col3.metric(
    "Single-order Customers",
    f"{single_order_customers:,}"
)

col4.metric(
    "Repeat Rate",
    f"{repeat_rate:.2f}%"
)

col5, col6 = st.columns(2)

col5.metric(
    "Total Night Orders",
    f"{total_night_orders:,}"
)

col6.metric(
    "Avg. Orders per Customer",
    f"{average_orders_per_customer:.2f}"
)


# --------------------------------------------------
# 11. REPEAT VS SINGLE-ORDER CUSTOMERS
# --------------------------------------------------

st.divider()

st.subheader("🔁 Repeat vs Single-order Customers")

behaviour = pd.DataFrame({
    "Customer Type": [
        "Repeat Customers",
        "Single-order Customers"
    ],
    "Customers": [
        repeat_customers,
        single_order_customers
    ]
})

fig = px.pie(
    behaviour,
    names="Customer Type",
    values="Customers",
    hole=0.45,
    title="Night Customer Repeat Behaviour"
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 12. ORDER FREQUENCY DISTRIBUTION
# --------------------------------------------------

st.subheader("📈 Night Orders per Customer")

frequency = (
    customer_data
    .groupby("night_orders")
    .size()
    .reset_index(name="customers")
)

fig_frequency = px.bar(
    frequency,
    x="night_orders",
    y="customers",
    text="customers",
    title="Customer Order Frequency",
    labels={
        "night_orders": "Number of Night Orders",
        "customers": "Number of Customers"
    }
)

st.plotly_chart(
    fig_frequency,
    use_container_width=True
)


# --------------------------------------------------
# 13. CUSTOMER-LEVEL DATA TABLE
# --------------------------------------------------

st.subheader("📋 Customer-level Analysis")

st.dataframe(
    customer_data,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 14. BUSINESS INSIGHTS
# --------------------------------------------------

st.divider()

st.subheader("💡 Business Insights")

col1, col2 = st.columns(2)

col1.metric(
    "Repeat Customer Share",
    f"{repeat_rate:.2f}%"
)

col2.metric(
    "Average Night Orders",
    f"{average_orders_per_customer:.2f}"
)

st.info(
    f"Out of {total_customers:,} customers who placed at least "
    f"one delivered night order after launch, "
    f"{repeat_customers:,} placed two or more night orders. "
    f"The repeat customer rate is {repeat_rate:.2f}%."
)


# --------------------------------------------------
# 15. VALIDATION
# --------------------------------------------------

st.subheader("✅ Data Validation")

validation = pd.DataFrame({
    "Metric": [
        "Total Night Customers",
        "Repeat Customers",
        "Single-order Customers",
        "Total Night Orders"
    ],
    "Value": [
        total_customers,
        repeat_customers,
        single_order_customers,
        total_night_orders
    ]
})

st.dataframe(
    validation,
    use_container_width=True,
    hide_index=True
)

if repeat_customers + single_order_customers == total_customers:
    st.success("Customer classification validation passed.")
else:
    st.error("Customer classification validation failed.")


# --------------------------------------------------
# 16. CLOSE CONNECTION
# --------------------------------------------------

con.close()
