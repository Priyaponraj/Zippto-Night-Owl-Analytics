
import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE TITLE AND CONSTANTS
# --------------------------------------------------

st.title("🏙️ City-wise Night Analytics")
st.caption("Night Grocery Delivery Performance by City")

LAUNCH_DATE = "2026-09-28"

GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0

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
# 3. LOAD REQUIRED DATASETS
# --------------------------------------------------

@st.cache_data
def load_data(data_folder):

    data_folder = Path(data_folder)

    required_files = [
        "orders_clean.csv",
        "stores_cleaned.csv",
        "cost_rider_by_hour_cleaned.csv"
    ]

    for filename in required_files:
        if not (data_folder / filename).exists():
            raise FileNotFoundError(
                f"Missing file: {data_folder / filename}"
            )

    orders = pd.read_csv(data_folder / "orders_clean.csv")
    stores = pd.read_csv(data_folder / "stores_cleaned.csv")
    rider_cost = pd.read_csv(
        data_folder / "cost_rider_by_hour_cleaned.csv"
    )

    return orders, stores, rider_cost


try:
    orders, stores, rider_cost = load_data(DATA_DIR)

    st.success("City analysis datasets loaded successfully!")

except Exception as e:
    st.error(f"Data loading failed: {e}")
    st.stop()


# --------------------------------------------------
# 4. VALIDATE REQUIRED COLUMNS
# --------------------------------------------------

required_order_columns = {
    "order_id",
    "city",
    "created_at",
    "status",
    "gmv",
    "discount",
    "delivery_fee"
}

required_store_columns = {
    "city",
    "night_enabled"
}

required_rider_columns = {
    "hour",
    "rider_cost_per_order"
}

missing_orders = required_order_columns - set(orders.columns)
missing_stores = required_store_columns - set(stores.columns)
missing_riders = required_rider_columns - set(rider_cost.columns)

if missing_orders:
    st.error(f"Missing columns in orders_clean.csv: {sorted(missing_orders)}")
    st.stop()

if missing_stores:
    st.error(f"Missing columns in stores_cleaned.csv: {sorted(missing_stores)}")
    st.stop()

if missing_riders:
    st.error(
        "Missing columns in cost_rider_by_hour_cleaned.csv: "
        f"{sorted(missing_riders)}"
    )
    st.stop()


# --------------------------------------------------
# 5. DUCKDB CONNECTION
# --------------------------------------------------

con = duckdb.connect(":memory:")

con.register("orders_df", orders)
con.register("stores_df", stores)
con.register("rider_cost_df", rider_cost)


# --------------------------------------------------
# 6. PARSE ORDERS
# --------------------------------------------------
# IMPORTANT:
# orders_clean.csv already contains IST timestamps.
# Do not convert from UTC again.

con.execute("""
CREATE VIEW parsed_orders AS
SELECT
    *,
    TRY_CAST(created_at AS TIMESTAMP) AS ist_time,
    UPPER(TRIM(CAST(status AS VARCHAR))) AS clean_status,
    TRY_CAST(gmv AS DOUBLE) AS clean_gmv,
    TRY_CAST(discount AS DOUBLE) AS clean_discount,
    TRY_CAST(delivery_fee AS DOUBLE) AS clean_delivery_fee
FROM orders_df
""")


# All delivered orders with valid timestamps
con.execute("""
CREATE VIEW delivered_orders AS
SELECT *
FROM parsed_orders
WHERE clean_status = 'DELIVERED'
  AND ist_time IS NOT NULL
""")


# --------------------------------------------------
# 7. ANALYSIS PERIOD
# --------------------------------------------------
# Use all orders to identify the dataset's last date,
# including cancelled or non-delivered orders.
# This ensures zero-order nights are included.

period = con.execute(f"""
SELECT
    MAX(CAST(ist_time AS DATE)) AS last_date
FROM parsed_orders
WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
""").df()

last_date = period.loc[0, "last_date"]

if pd.isna(last_date):
    st.warning(
        "No orders were found on or after the launch date "
        f"({LAUNCH_DATE})."
    )
    con.close()
    st.stop()

total_nights = (
    pd.Timestamp(last_date) - pd.Timestamp(LAUNCH_DATE)
).days + 1

if total_nights <= 0:
    st.warning("No valid analysis nights found.")
    con.close()
    st.stop()


# --------------------------------------------------
# 8. CITY-WISE NIGHT PROFITABILITY
# --------------------------------------------------

city_profitability = con.execute(f"""

WITH night_orders AS (

    SELECT *
    FROM delivered_orders

    WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
      AND EXTRACT(HOUR FROM ist_time) >= 0
      AND EXTRACT(HOUR FROM ist_time) < 4
),

rider_cost_by_hour AS (

    SELECT
        TRY_CAST(hour AS INTEGER) AS hour,
        MAX(TRY_CAST(rider_cost_per_order AS DOUBLE))
            AS rider_cost_per_order

    FROM rider_cost_df

    GROUP BY TRY_CAST(hour AS INTEGER)
),

order_margin AS (

    SELECT
        n.city,

        COUNT(*) AS night_orders,

        SUM(
            {GROSS_MARGIN} *
            (
                COALESCE(n.clean_gmv, 0)
                - COALESCE(n.clean_discount, 0)
            )
            + COALESCE(n.clean_delivery_fee, 0)
            - COALESCE(r.rider_cost_per_order, 0)
            - {PACKAGING_COST}
        ) AS order_contribution

    FROM night_orders n

    LEFT JOIN rider_cost_by_hour r
        ON EXTRACT(HOUR FROM n.ist_time) = r.hour

    GROUP BY n.city
),

night_stores AS (

    SELECT
        city,

        COUNT(*) AS enabled_stores

    FROM stores_df

    WHERE LOWER(
        TRIM(CAST(night_enabled AS VARCHAR))
    ) IN ('true', '1', 'yes')

    GROUP BY city
),

city_fixed_cost AS (

    SELECT
        city,
        enabled_stores,

        enabled_stores
        * {NIGHT_STORE_COST}
        * {total_nights} AS total_fixed_cost

    FROM night_stores
)

SELECT

    s.city,

    s.enabled_stores,

    COALESCE(o.night_orders, 0) AS night_orders,

    ROUND(
        COALESCE(o.order_contribution, 0),
        2
    ) AS order_contribution,

    ROUND(
        s.total_fixed_cost,
        2
    ) AS night_store_cost,

    ROUND(
        COALESCE(o.order_contribution, 0)
        - s.total_fixed_cost,
        2
    ) AS total_contribution_margin,

    ROUND(
        (
            COALESCE(o.order_contribution, 0)
            - s.total_fixed_cost
        ) / NULLIF(o.night_orders, 0),
        2
    ) AS cm_per_night_order

FROM city_fixed_cost s

LEFT JOIN order_margin o
    ON s.city = o.city

ORDER BY
    cm_per_night_order ASC NULLS LAST

""").df()


# --------------------------------------------------
# 9. ANALYSIS PERIOD INFORMATION
# --------------------------------------------------

st.header("📅 Analysis Period")

col1, col2, col3 = st.columns(3)

col1.metric("Launch Date", LAUNCH_DATE)
col2.metric("Last Data Date", str(last_date))
col3.metric("Calendar Nights", f"{total_nights:,}")

st.caption(
    "Night period: 12:00 AM to before 4:00 AM IST. "
    "Fixed store cost includes every calendar night in the analysis period."
)


# --------------------------------------------------
# 10. DISPLAY CITY PROFITABILITY
# --------------------------------------------------

st.header("📊 Night Contribution Margin by City")

st.dataframe(
    city_profitability,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 11. CONTRIBUTION MARGIN CHART
# --------------------------------------------------

st.subheader("💰 Contribution Margin per Night Order")

chart_data = city_profitability.dropna(
    subset=["cm_per_night_order"]
)

if not chart_data.empty:

    fig_city = px.bar(
        chart_data,
        x="city",
        y="cm_per_night_order",
        color="cm_per_night_order",
        text_auto=".2f",
        title="Contribution Margin per Night Order by City",
        labels={
            "city": "City",
            "cm_per_night_order": "CM per Night Order (₹)"
        }
    )

    fig_city.add_hline(
        y=0,
        line_dash="dash",
        annotation_text="Break-even"
    )

    st.plotly_chart(
        fig_city,
        use_container_width=True
    )

else:
    st.info("No city has night orders in the selected analysis period.")


# --------------------------------------------------
# 12. NIGHT ORDERS BY CITY
# --------------------------------------------------

st.subheader("🌙 Night Orders by City")

fig_orders = px.bar(
    city_profitability,
    x="city",
    y="night_orders",
    text="night_orders",
    title="Night Delivered Orders by City",
    labels={
        "city": "City",
        "night_orders": "Night Orders"
    }
)

st.plotly_chart(
    fig_orders,
    use_container_width=True
)


# --------------------------------------------------
# 13. BUSINESS INSIGHTS
# --------------------------------------------------

valid_cities = city_profitability.dropna(
    subset=["cm_per_night_order"]
)

if not valid_cities.empty:

    worst_city = valid_cities.iloc[0]
    best_city = valid_cities.iloc[-1]

    st.subheader("💡 City Performance Insights")

    col1, col2 = st.columns(2)

    col1.metric(
        "Lowest CM per Night Order",
        f"₹{worst_city['cm_per_night_order']:.2f}",
        worst_city["city"]
    )

    col2.metric(
        "Highest CM per Night Order",
        f"₹{best_city['cm_per_night_order']:.2f}",
        best_city["city"]
    )

    st.info(
        f"{best_city['city']} has the highest contribution margin "
        f"per night order, while {worst_city['city']} has the lowest."
    )


# --------------------------------------------------
# 14. COST FORMULA
# --------------------------------------------------

with st.expander("ℹ️ Understand the Contribution Margin Formula"):

    st.markdown("""
    **Order Contribution**

    `0.22 × (GMV - Discount) + Delivery Fee - Rider Cost - ₹7`

    **Total Night Store Cost**

    `Enabled Stores × ₹2,300 × Calendar Nights`

    **Total Contribution Margin**

    `Order Contribution - Total Night Store Cost`

    **Contribution Margin per Night Order**

    `Total Contribution Margin / Night Delivered Orders`

    Note: Cities with enabled stores but zero night orders
    are included in the table. Their CM per order is shown as
    blank because division by zero is undefined.
    """)


# --------------------------------------------------
# 15. CLOSE CONNECTION
# --------------------------------------------------

con.close()
