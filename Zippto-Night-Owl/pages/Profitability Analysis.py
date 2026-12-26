
import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Zippto Profitability Analysis",
    page_icon="💰",
    layout="wide"
)

st.title("💰 Zippto Profitability Analysis")
st.caption("Night vs Day Contribution Margin Analysis")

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
# 3. LOAD DATASETS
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

    orders = pd.read_csv(
        data_folder / "orders_clean.csv"
    )

    stores = pd.read_csv(
        data_folder / "stores_cleaned.csv"
    )

    rider_cost = pd.read_csv(
        data_folder / "cost_rider_by_hour_cleaned.csv"
    )

    return orders, stores, rider_cost


try:
    orders, stores, rider_cost = load_data(DATA_DIR)

    st.success("Profitability datasets loaded successfully!")

except Exception as e:
    st.error(f"Data loading failed: {e}")
    st.stop()


# --------------------------------------------------
# 4. VALIDATE REQUIRED COLUMNS
# --------------------------------------------------

required_order_columns = {
    "order_id",
    "created_at",
    "status",
    "gmv",
    "discount",
    "delivery_fee"
}

required_store_columns = {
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
    st.error(
        f"Missing orders columns: {sorted(missing_orders)}"
    )
    st.stop()

if missing_stores:
    st.error(
        f"Missing store columns: {sorted(missing_stores)}"
    )
    st.stop()

if missing_riders:
    st.error(
        f"Missing rider cost columns: {sorted(missing_riders)}"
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
# orders_clean.csv timestamps are already IST.
# Do not convert UTC to IST again.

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


# --------------------------------------------------
# 7. VALID DELIVERED ORDERS
# --------------------------------------------------

con.execute(f"""
CREATE VIEW valid_orders AS
SELECT *
FROM parsed_orders
WHERE clean_status = 'DELIVERED'
  AND ist_time IS NOT NULL
  AND ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
""")


# --------------------------------------------------
# 8. ANALYSIS PERIOD
# --------------------------------------------------
# Use all valid timestamped orders after launch to find
# the last date, not only night delivered orders.
# This includes calendar nights with zero night orders.

date_info = con.execute(f"""
SELECT
    MAX(CAST(ist_time AS DATE)) AS last_date
FROM parsed_orders
WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
""").df()

last_date = date_info.loc[0, "last_date"]

if pd.isna(last_date):
    st.warning(
        "No records found on or after the launch date."
    )
    con.close()
    st.stop()

total_nights = (
    pd.Timestamp(last_date) - pd.Timestamp(LAUNCH_DATE)
).days + 1

if total_nights <= 0:
    st.warning("Invalid analysis period.")
    con.close()
    st.stop()


# --------------------------------------------------
# 9. CONTRIBUTION MARGIN ANALYSIS
# --------------------------------------------------

profitability = con.execute(f"""

WITH periods AS (

    SELECT 'Night' AS period
    UNION ALL
    SELECT 'Day' AS period

),

rider_costs AS (

    SELECT
        TRY_CAST(hour AS INTEGER) AS hour,

        MAX(
            TRY_CAST(rider_cost_per_order AS DOUBLE)
        ) AS rider_cost_per_order

    FROM rider_cost_df

    GROUP BY TRY_CAST(hour AS INTEGER)

),

classified_orders AS (

    SELECT
        CASE
            WHEN EXTRACT(HOUR FROM v.ist_time) < 4
                THEN 'Night'
            ELSE 'Day'
        END AS period,

        v.order_id,
        EXTRACT(HOUR FROM v.ist_time) AS order_hour,

        COALESCE(v.clean_gmv, 0) AS gmv,
        COALESCE(v.clean_discount, 0) AS discount,
        COALESCE(v.clean_delivery_fee, 0) AS delivery_fee

    FROM valid_orders v

),

order_margin AS (

    SELECT
        o.period,

        COUNT(DISTINCT o.order_id) AS delivered_orders,

        SUM(
            {GROSS_MARGIN} * (o.gmv - o.discount)
            + o.delivery_fee
            - COALESCE(r.rider_cost_per_order, 0)
            - {PACKAGING_COST}
        ) AS order_contribution

    FROM classified_orders o

    LEFT JOIN rider_costs r
        ON o.order_hour = r.hour

    GROUP BY o.period

),

night_store_count AS (

    SELECT
        COUNT(*) AS enabled_stores

    FROM stores_df

    WHERE LOWER(
        TRIM(CAST(night_enabled AS VARCHAR))
    ) IN ('true', '1', 'yes')

),

fixed_cost AS (

    SELECT
        enabled_stores,

        enabled_stores
        * {NIGHT_STORE_COST}
        * {total_nights} AS night_fixed_cost

    FROM night_store_count

)

SELECT

    p.period,

    COALESCE(o.delivered_orders, 0) AS delivered_orders,

    ROUND(
        COALESCE(o.order_contribution, 0),
        2
    ) AS order_contribution,

    CASE
        WHEN p.period = 'Night'
        THEN ROUND(f.night_fixed_cost, 2)
        ELSE 0
    END AS fixed_cost,

    ROUND(
        COALESCE(o.order_contribution, 0)
        -
        CASE
            WHEN p.period = 'Night'
            THEN f.night_fixed_cost
            ELSE 0
        END,
        2
    ) AS total_contribution_margin,

    ROUND(
        (
            COALESCE(o.order_contribution, 0)
            -
            CASE
                WHEN p.period = 'Night'
                THEN f.night_fixed_cost
                ELSE 0
            END
        ) / NULLIF(o.delivered_orders, 0),
        2
    ) AS cm_per_order

FROM periods p

LEFT JOIN order_margin o
    ON p.period = o.period

CROSS JOIN fixed_cost f

ORDER BY
    CASE
        WHEN p.period = 'Night' THEN 1
        ELSE 2
    END

""").df()


# --------------------------------------------------
# 10. DISPLAY ANALYSIS PERIOD
# --------------------------------------------------

st.header("📅 Analysis Period")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Launch Date",
    LAUNCH_DATE
)

col2.metric(
    "Last Data Date",
    str(last_date)
)

col3.metric(
    "Calendar Nights",
    f"{total_nights:,}"
)


# --------------------------------------------------
# 11. DISPLAY PROFITABILITY TABLE
# --------------------------------------------------

st.divider()

st.header("📊 Contribution Margin Summary")

st.dataframe(
    profitability,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 12. KPI METRICS
# --------------------------------------------------

night = profitability[
    profitability["period"] == "Night"
].iloc[0]

day = profitability[
    profitability["period"] == "Day"
].iloc[0]

night_cm = float(night["total_contribution_margin"])
day_cm = float(day["total_contribution_margin"])

night_cm_order = night["cm_per_order"]
day_cm_order = day["cm_per_order"]

night_orders = int(night["delivered_orders"])
day_orders = int(day["delivered_orders"])

st.divider()

st.subheader("💵 Key Profitability Indicators")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Night Total CM",
    f"₹{night_cm:,.2f}"
)

col2.metric(
    "Day Total CM",
    f"₹{day_cm:,.2f}"
)

col3.metric(
    "Night CM / Order",
    (
        f"₹{night_cm_order:,.2f}"
        if pd.notna(night_cm_order)
        else "N/A"
    )
)

col4, col5, col6 = st.columns(3)

col4.metric(
    "Night Delivered Orders",
    f"{night_orders:,}"
)

col5.metric(
    "Day Delivered Orders",
    f"{day_orders:,}"
)

col6.metric(
    "Night Fixed Store Cost",
    f"₹{night['fixed_cost']:,.2f}"
)


# --------------------------------------------------
# 13. TOTAL CONTRIBUTION MARGIN CHART
# --------------------------------------------------

st.divider()

st.subheader("📈 Contribution Margin by Period")

fig_cm = px.bar(
    profitability,
    x="period",
    y="total_contribution_margin",
    color="period",
    text_auto=".2s",
    title="Night vs Day Total Contribution Margin",
    labels={
        "period": "Period",
        "total_contribution_margin": "Contribution Margin (₹)"
    }
)

fig_cm.add_hline(
    y=0,
    line_dash="dash",
    annotation_text="Break-even"
)

st.plotly_chart(
    fig_cm,
    use_container_width=True
)


# --------------------------------------------------
# 14. CONTRIBUTION MARGIN PER ORDER
# --------------------------------------------------

st.subheader("📦 Contribution Margin per Delivered Order")

cm_chart_data = profitability.dropna(
    subset=["cm_per_order"]
)

if not cm_chart_data.empty:

    fig_order = px.bar(
        cm_chart_data,
        x="period",
        y="cm_per_order",
        color="period",
        text_auto=".2f",
        title="Contribution Margin per Delivered Order",
        labels={
            "period": "Period",
            "cm_per_order": "CM per Order (₹)"
        }
    )

    fig_order.add_hline(
        y=0,
        line_dash="dash",
        annotation_text="Break-even"
    )

    st.plotly_chart(
        fig_order,
        use_container_width=True
    )

else:
    st.info("No delivered orders available for per-order comparison.")


# --------------------------------------------------
# 15. ORDER CONTRIBUTION VS FIXED COST
# --------------------------------------------------

st.subheader("🏪 Order Contribution vs Fixed Store Cost")

cost_comparison = pd.DataFrame({
    "Period": ["Night", "Day"],
    "Order Contribution": [
        float(night["order_contribution"]),
        float(day["order_contribution"])
    ],
    "Fixed Store Cost": [
        float(night["fixed_cost"]),
        float(day["fixed_cost"])
    ]
})

cost_comparison = cost_comparison.melt(
    id_vars="Period",
    var_name="Metric",
    value_name="Amount"
)

fig_cost = px.bar(
    cost_comparison,
    x="Period",
    y="Amount",
    color="Metric",
    barmode="group",
    title="Order Contribution and Fixed Store Cost",
    labels={
        "Period": "Period",
        "Amount": "Amount (₹)"
    }
)

st.plotly_chart(
    fig_cost,
    use_container_width=True
)


# --------------------------------------------------
# 16. BUSINESS INSIGHTS
# --------------------------------------------------

st.divider()

st.subheader("💡 Business Insights")

if night_cm < 0:

    st.warning(
        f"Night operations generated a negative contribution "
        f"margin of ₹{night_cm:,.2f}. Review night store costs, "
        "rider costs, delivery fees and order economics."
    )

else:

    st.success(
        f"Night operations generated a positive contribution "
        f"margin of ₹{night_cm:,.2f}."
    )

if pd.notna(night_cm_order) and pd.notna(day_cm_order):

    st.write(
        f"- Night CM per order: **₹{night_cm_order:,.2f}**."
    )

    st.write(
        f"- Day CM per order: **₹{day_cm_order:,.2f}**."
    )

if night_orders > 0 and day_orders > 0:

    if night_cm_order < day_cm_order:

        st.info(
            "Night contribution margin per order is lower than "
            "daytime contribution margin per order."
        )

    else:

        st.info(
            "Night contribution margin per order is higher than "
            "or equal to daytime contribution margin per order."
        )


# --------------------------------------------------
# 17. CONTRIBUTION MARGIN FORMULA
# --------------------------------------------------

with st.expander("ℹ️ Understand the Profitability Formula"):

    st.markdown("""
    **Order Contribution**

    `0.22 × (GMV - Discount) + Delivery Fee - Rider Cost - ₹7`

    **Night Fixed Store Cost**

    `Enabled Night Stores × ₹2,300 × Calendar Nights`

    **Total Contribution Margin**

    `Order Contribution - Fixed Store Cost`

    **Contribution Margin per Order**

    `Total Contribution Margin / Delivered Orders`

    Day operations do not receive the night fixed store charge.
    """)


# --------------------------------------------------
# 18. DATA VALIDATION
# --------------------------------------------------

st.divider()

st.subheader("✅ Data Validation")

validation = pd.DataFrame({
    "Metric": [
        "Night Delivered Orders",
        "Day Delivered Orders",
        "Total Delivered Orders",
        "Night Fixed Store Cost",
        "Calendar Nights"
    ],
    "Value": [
        night_orders,
        day_orders,
        night_orders + day_orders,
        f"₹{night['fixed_cost']:,.2f}",
        total_nights
    ]
})

st.dataframe(
    validation,
    use_container_width=True,
    hide_index=True
)

if night_orders + day_orders == len(
    con.execute("SELECT * FROM valid_orders").df()
):
    st.success("Night and Day order classification validation passed.")
else:
    st.warning(
        "Check order counts. The validation may differ if order IDs "
        "are duplicated in the delivered dataset."
    )


# --------------------------------------------------
# 19. CLOSE CONNECTION
# --------------------------------------------------

con.close()
