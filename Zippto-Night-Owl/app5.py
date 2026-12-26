import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
from pathlib import Path

# ==========================================================
# ZIPPTO NIGHT OWL ANALYTICS DASHBOARD
# Uses orders_clean.csv (timestamps are already IST)
# ==========================================================

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Analytics Dashboard")
st.caption("16-Week Grocery Delivery Performance Analysis")

# -------------------- CONFIGURATION -------------------------

DATA_DIR = Path(__file__).parent / "data" / "cleaned"

LAUNCH_DATE = "2026-09-28"
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4

GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0

# -------------------- LOAD DATA ----------------------------

@st.cache_data
def load_data():
    required_files = {
        "orders": "orders_clean.csv",
        "customers": "customers_cleaned.csv",
        "stores": "stores_cleaned.csv",
        "riders": "riders_cleaned.csv",
        "experiments": "experiments_assignment_cleaned.csv",
        "rider_cost": "cost_rider_by_hour_cleaned.csv",
    }

    loaded = {}
    missing = []

    for key, filename in required_files.items():
        path = DATA_DIR / filename
        if not path.exists():
            missing.append(str(path))
        else:
            loaded[key] = pd.read_csv(path)

    if missing:
        raise FileNotFoundError(
            "Missing required file(s):\n" + "\n".join(missing)
        )

    return loaded


try:
    data = load_data()
except Exception as exc:
    st.error(f"Could not load datasets: {exc}")
    st.stop()

orders = data["orders"].copy()
customers = data["customers"].copy()
stores = data["stores"].copy()
riders = data["riders"].copy()
experiments = data["experiments"].copy()
rider_cost = data["rider_cost"].copy()

# -------------------- COLUMN VALIDATION --------------------

required_order_columns = [
    "order_id", "customer_id", "store_id", "rider_id", "city",
    "created_at", "status", "gmv", "discount", "delivery_fee",
    "promised_minutes", "delivered_minutes", "is_refund",
    "original_order_id"
]

missing_order_columns = [
    col for col in required_order_columns if col not in orders.columns
]

if missing_order_columns:
    st.error(
        "orders_clean.csv is missing required columns: "
        + ", ".join(missing_order_columns)
    )
    st.stop()

for col in ["gmv", "discount", "delivery_fee",
            "promised_minutes", "delivered_minutes"]:
    orders[col] = pd.to_numeric(orders[col], errors="coerce")

# CSV timestamps supplied by the user are already IST:
# example: 2026-08-03 06:00:00. Do NOT convert timezone again.
orders["created_at"] = pd.to_datetime(
    orders["created_at"], errors="coerce"
)

orders["status"] = orders["status"].astype(str).str.strip().str.upper()
orders["city"] = orders["city"].astype(str).str.strip().str.title()
orders["is_refund"] = (
    orders["is_refund"].astype(str).str.strip().str.lower()
    .isin(["true", "1", "yes"])
)

# Supporting numeric columns
if "hour" in rider_cost.columns:
    rider_cost["hour"] = pd.to_numeric(rider_cost["hour"], errors="coerce")
if "rider_cost_per_order" in rider_cost.columns:
    rider_cost["rider_cost_per_order"] = pd.to_numeric(
        rider_cost["rider_cost_per_order"], errors="coerce"
    )

# -------------------- DUCKDB SETUP -------------------------

con = duckdb.connect(":memory:")
con.register("orders_df", orders)
con.register("customers_df", customers)
con.register("stores_df", stores)
con.register("riders_df", riders)
con.register("experiments_df", experiments)
con.register("rider_cost_df", rider_cost)

con.execute("""
CREATE VIEW parsed_orders AS
SELECT
    *,
    TRY_CAST(created_at AS TIMESTAMP) AS ist_time
FROM orders_df
""")

con.execute("""
CREATE VIEW delivered_orders AS
SELECT *
FROM parsed_orders
WHERE status = 'DELIVERED'
  AND ist_time IS NOT NULL
""")

# -------------------- TOP-LEVEL KPI ------------------------

st.divider()
st.header("📌 Business Overview")

overview = con.execute("""
SELECT
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT customer_id) AS customers,
    COUNT(DISTINCT store_id) AS stores,
    COUNT(DISTINCT rider_id) AS riders,
    SUM(gmv) AS delivered_gmv
FROM delivered_orders
""").df().iloc[0]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Delivered Orders", f"{int(overview['delivered_orders']):,}")
k2.metric("Customers", f"{int(overview['customers']):,}")
k3.metric("Stores", f"{int(overview['stores']):,}")
k4.metric("Riders", f"{int(overview['riders']):,}")
k5.metric("Delivered GMV", f"₹{overview['delivered_gmv']:,.0f}")

# -------------------- POST-LAUNCH BASE ---------------------

launch_orders = con.execute(f"""
SELECT
    *,
    EXTRACT(HOUR FROM ist_time) AS order_hour,
    CASE
        WHEN EXTRACT(HOUR FROM ist_time) >= {NIGHT_START_HOUR}
         AND EXTRACT(HOUR FROM ist_time) < {NIGHT_END_HOUR}
        THEN 'Night'
        ELSE 'Day'
    END AS period
FROM delivered_orders
WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
""").df()

if launch_orders.empty:
    st.warning("No delivered orders were found on or after the launch date.")
    con.close()
    st.stop()

con.register("launch_orders_df", launch_orders)
con.execute("CREATE VIEW launch_orders AS SELECT * FROM launch_orders_df")

# -------------------- NIGHT VS DAY -------------------------

st.divider()
st.header("🌙 Night vs Day Performance")

night_day = con.execute("""
SELECT
    period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS avg_order_value,
    ROUND(
        100.0 * AVG(
            CASE
                WHEN promised_minutes IS NULL OR delivered_minutes IS NULL
                THEN NULL
                WHEN delivered_minutes <= promised_minutes THEN 1.0
                ELSE 0.0
            END
        ), 2
    ) AS on_time_pct
FROM launch_orders
GROUP BY period
ORDER BY CASE WHEN period = 'Night' THEN 1 ELSE 2 END
""").df()

night_row = night_day[night_day["period"] == "Night"]
day_row = night_day[night_day["period"] == "Day"]

m1, m2, m3, m4 = st.columns(4)
night_count = int(night_row.iloc[0]["delivered_orders"]) if not night_row.empty else 0
day_count = int(day_row.iloc[0]["delivered_orders"]) if not day_row.empty else 0
total_post_launch = night_count + day_count
night_share = 100 * night_count / total_post_launch if total_post_launch else 0
m1.metric("Night Orders", f"{night_count:,}")
m2.metric("Day Orders", f"{day_count:,}")
m3.metric("Night Order Share", f"{night_share:.2f}%")
m4.metric("Post-Launch Orders", f"{total_post_launch:,}")

st.subheader("Night vs Day KPI Summary")
st.dataframe(night_day, use_container_width=True, hide_index=True)

fig_period = px.bar(
    night_day, x="period", y="delivered_orders", color="period",
    text="delivered_orders", title="Delivered Orders: Night vs Day"
)
st.plotly_chart(fig_period, use_container_width=True)

fig_aov = px.bar(
    night_day, x="period", y="avg_order_value", color="period",
    text_auto=".2f", title="Average Order Value: Night vs Day",
    labels={"avg_order_value": "AOV (₹)", "period": "Period"}
)
st.plotly_chart(fig_aov, use_container_width=True)

fig_ontime = px.bar(
    night_day, x="period", y="on_time_pct", color="period",
    text_auto=".2f", title="On-Time Delivery: Night vs Day",
    labels={"on_time_pct": "On-Time Delivery (%)", "period": "Period"}
)
st.plotly_chart(fig_ontime, use_container_width=True)

# -------------------- CITY NET GMV -------------------------

st.divider()
st.header("🏙️ City-wise Net GMV")

refunds_by_order = con.execute("""
SELECT
    original_order_id,
    SUM(ABS(gmv)) AS refunded_gmv
FROM parsed_orders
WHERE status = 'REFUNDED'
  AND original_order_id IS NOT NULL
GROUP BY original_order_id
""").df()

con.register("refunds_by_order_df", refunds_by_order)
con.execute("""
CREATE VIEW refunds_by_order AS
SELECT * FROM refunds_by_order_df
""")

city_gmv = con.execute("""
SELECT
    o.city,
    ROUND(SUM(o.gmv - COALESCE(r.refunded_gmv, 0)), 2) AS net_gmv
FROM launch_orders o
LEFT JOIN refunds_by_order r
    ON o.order_id = r.original_order_id
GROUP BY o.city
ORDER BY net_gmv DESC
""").df()

st.dataframe(city_gmv, use_container_width=True, hide_index=True)
fig_city_gmv = px.bar(
    city_gmv, x="city", y="net_gmv", text_auto=".2s",
    title="Net GMV by City",
    labels={"city": "City", "net_gmv": "Net GMV (₹)"}
)
st.plotly_chart(fig_city_gmv, use_container_width=True)

# -------------------- CITY NIGHT PROFITABILITY -------------

st.divider()
st.header("💰 City-wise Night Profitability")

# Night order contribution before fixed store-night costs.
# Rider cost is matched using the IST order hour.
city_profitability = con.execute(f"""
WITH night_orders AS (
    SELECT *
    FROM launch_orders
    WHERE period = 'Night'
),
rider_cost_by_hour AS (
    SELECT
        hour,
        MAX(rider_cost_per_order) AS rider_cost_per_order
    FROM rider_cost_df
    GROUP BY hour
),
refunds AS (
    SELECT
        original_order_id,
        SUM(ABS(gmv)) AS refunded_gmv
    FROM parsed_orders
    WHERE status = 'REFUNDED'
      AND original_order_id IS NOT NULL
    GROUP BY original_order_id
),
order_contribution AS (
    SELECT
        n.order_id,
        n.city,
        (
            {GROSS_MARGIN} * (COALESCE(n.gmv, 0) - COALESCE(n.discount, 0))
            + COALESCE(n.delivery_fee, 0)
            - COALESCE(rc.rider_cost_per_order, 0)
            - {PACKAGING_COST}
            - {GROSS_MARGIN} * COALESCE(r.refunded_gmv, 0)
        ) AS contribution_after_refunds
    FROM night_orders n
    LEFT JOIN rider_cost_by_hour rc
        ON n.order_hour = rc.hour
    LEFT JOIN refunds r
        ON n.order_id = r.original_order_id
),
city_order_margin AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(contribution_after_refunds) AS order_contribution
    FROM order_contribution
    GROUP BY city
),
enabled_stores AS (
    SELECT
        city,
        COUNT(DISTINCT store_id) AS enabled_store_count
    FROM stores_df
    WHERE LOWER(TRIM(CAST(night_enabled AS VARCHAR)))
        IN ('true', '1', 'yes')
    GROUP BY city
),
date_bounds AS (
    SELECT
        DATE_DIFF(
            'day',
            DATE '{LAUNCH_DATE}',
            MAX(CAST(ist_time AS DATE))
        ) + 1 AS operating_nights
    FROM delivered_orders
    WHERE ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
),
fixed_cost AS (
    SELECT
        e.city,
        e.enabled_store_count * d.operating_nights * {NIGHT_STORE_COST}
            AS total_store_night_cost
    FROM enabled_stores e
    CROSS JOIN date_bounds d
)
SELECT
    COALESCE(m.city, f.city) AS city,
    COALESCE(m.night_orders, 0) AS night_orders,
    ROUND(COALESCE(m.order_contribution, 0), 2) AS order_contribution_after_refunds,
    ROUND(COALESCE(f.total_store_night_cost, 0), 2) AS night_store_cost,
    ROUND(
        COALESCE(m.order_contribution, 0)
        - COALESCE(f.total_store_night_cost, 0), 2
    ) AS total_contribution_after_store_cost,
    ROUND(
        (
            COALESCE(m.order_contribution, 0)
            - COALESCE(f.total_store_night_cost, 0)
        ) / NULLIF(COALESCE(m.night_orders, 0), 0), 2
    ) AS cm_per_night_order
FROM city_order_margin m
FULL OUTER JOIN fixed_cost f
    ON m.city = f.city
ORDER BY cm_per_night_order ASC NULLS FIRST
""").df()

st.dataframe(city_profitability, use_container_width=True, hide_index=True)

city_plot = city_profitability[city_profitability["night_orders"] > 0]
if not city_plot.empty:
    fig_city_cm = px.bar(
        city_plot, x="city", y="cm_per_night_order",
        color="cm_per_night_order", text_auto=".2f",
        title="Contribution Margin per Night Order by City",
        labels={"cm_per_night_order": "CM per Night Order (₹)"}
    )
    st.plotly_chart(fig_city_cm, use_container_width=True)
    worst = city_plot.sort_values("cm_per_night_order").iloc[0]
    st.warning(
        f"Lowest night contribution margin: {worst['city']} "
        f"(₹{worst['cm_per_night_order']:.2f} per order)."
    )

# -------------------- NIGHT TRENDS -------------------------

st.divider()
st.header("📈 Night Order Trends")

night_trends = con.execute("""
SELECT
    CAST(ist_time AS DATE) AS order_date,
    COUNT(*) AS night_orders,
    ROUND(SUM(gmv), 2) AS night_gmv,
    ROUND(AVG(gmv), 2) AS night_aov
FROM launch_orders
WHERE period = 'Night'
GROUP BY CAST(ist_time AS DATE)
ORDER BY order_date
""").df()

if not night_trends.empty:
    a, b = st.columns(2)
    a.metric("Active Night Dates", f"{len(night_trends):,}")
    b.metric("Average Night Orders / Active Date",
             f"{night_trends['night_orders'].mean():,.0f}")
    st.plotly_chart(
        px.line(night_trends, x="order_date", y="night_orders",
                markers=True, title="Daily Night Orders"),
        use_container_width=True
    )
    st.plotly_chart(
        px.line(night_trends, x="order_date", y="night_gmv",
                markers=True, title="Daily Night GMV"),
        use_container_width=True
    )
    st.dataframe(night_trends, use_container_width=True, hide_index=True)

# -------------------- DELIVERY PERFORMANCE -----------------

st.divider()
st.header("🚴 Night Delivery Performance")

delivery_performance = con.execute("""
SELECT
    city,
    COUNT(*) AS total_night_orders,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivery_minutes,
    ROUND(
        100.0 * AVG(
            CASE
                WHEN promised_minutes IS NULL OR delivered_minutes IS NULL
                THEN NULL
                WHEN delivered_minutes <= promised_minutes THEN 1.0
                ELSE 0.0
            END
        ), 2
    ) AS on_time_pct
FROM launch_orders
WHERE period = 'Night'
GROUP BY city
ORDER BY on_time_pct DESC
""").df()

st.dataframe(delivery_performance, use_container_width=True, hide_index=True)
if not delivery_performance.empty:
    st.plotly_chart(
        px.bar(delivery_performance, x="city", y="avg_delivery_minutes",
               text_auto=".2f", title="Average Night Delivery Time by City"),
        use_container_width=True
    )
    st.plotly_chart(
        px.bar(delivery_performance, x="city", y="on_time_pct",
               text_auto=".2f", title="Night On-Time Delivery by City"),
        use_container_width=True
    )

# -------------------- REPEAT CUSTOMER ANALYSIS -------------

st.divider()
st.header("👥 Night Customer Repeat Behaviour")

repeat_analysis = con.execute("""
WITH customer_night_orders AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM launch_orders
    WHERE period = 'Night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,
    SUM(CASE WHEN night_orders > 1 THEN 1 ELSE 0 END) AS repeat_customers,
    SUM(CASE WHEN night_orders = 1 THEN 1 ELSE 0 END) AS single_order_customers,
    ROUND(
        100.0 * SUM(CASE WHEN night_orders > 1 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0), 2
    ) AS repeat_customer_rate_pct
FROM customer_night_orders
""").df()

if not repeat_analysis.empty:
    r = repeat_analysis.iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric("Night Customers", f"{int(r['total_night_customers']):,}")
    c2.metric("Repeat Customers", f"{int(r['repeat_customers']):,}")
    c3.metric("Repeat Rate", f"{r['repeat_customer_rate_pct']:.2f}%")
    repeat_chart = pd.DataFrame({
        "Customer Type": ["Repeat Customers", "Single-order Customers"],
        "Customers": [int(r["repeat_customers"]),
                      int(r["single_order_customers"])]
    })
    st.plotly_chart(
        px.pie(repeat_chart, names="Customer Type", values="Customers",
               hole=0.45, title="Night Customer Repeat Distribution"),
        use_container_width=True
    )

# -------------------- REFUND ANALYSIS ----------------------

st.divider()
st.header("💸 Night vs Day Refund Analysis")

refund_analysis = con.execute("""
SELECT
    o.period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.gmv), 2) AS delivered_gmv,
    ROUND(SUM(COALESCE(r.refunded_gmv, 0)), 2) AS refunded_gmv,
    ROUND(
        100.0 * SUM(COALESCE(r.refunded_gmv, 0))
        / NULLIF(SUM(o.gmv), 0), 2
    ) AS refund_rate_pct
FROM launch_orders o
LEFT JOIN refunds_by_order r
    ON o.order_id = r.original_order_id
GROUP BY o.period
ORDER BY CASE WHEN o.period = 'Night' THEN 1 ELSE 2 END
""").df()

st.dataframe(refund_analysis, use_container_width=True, hide_index=True)
if not refund_analysis.empty:
    st.plotly_chart(
        px.bar(refund_analysis, x="period", y="refund_rate_pct",
               color="period", text_auto=".2f",
               title="Refund Rate: Night vs Day"),
        use_container_width=True
    )

# -------------------- EXPERIMENT ANALYSIS ------------------

st.divider()
st.header("🧪 Free Delivery Experiment")

experiment_analysis = con.execute("""
WITH night_counts AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM launch_orders
    WHERE period = 'Night'
    GROUP BY customer_id
),
assignment AS (
    SELECT
        customer_id,
        LOWER(TRIM(CAST(experiment_group AS VARCHAR))) AS experiment_group
    FROM experiments_df
    WHERE customer_id IS NOT NULL
)
SELECT
    a.experiment_group,
    COUNT(DISTINCT a.customer_id) AS assigned_users,
    SUM(COALESCE(n.night_orders, 0)) AS total_night_orders,
    ROUND(AVG(COALESCE(n.night_orders, 0)), 4) AS orders_per_user
FROM assignment a
LEFT JOIN night_counts n
    ON a.customer_id = n.customer_id
GROUP BY a.experiment_group
ORDER BY a.experiment_group
""").df()

st.dataframe(experiment_analysis, use_container_width=True, hide_index=True)
if not experiment_analysis.empty:
    st.plotly_chart(
        px.bar(experiment_analysis, x="experiment_group",
               y="orders_per_user", color="experiment_group",
               text_auto=".4f",
               title="Night Orders per Assigned User"),
        use_container_width=True
    )

control = experiment_analysis[
    experiment_analysis["experiment_group"].isin(["control"])
]
treatment = experiment_analysis[
    experiment_analysis["experiment_group"].isin(
        ["free_delivery", "free", "treatment"]
    )
]
if not control.empty and not treatment.empty:
    control_value = float(control.iloc[0]["orders_per_user"])
    treatment_value = float(treatment.iloc[0]["orders_per_user"])
    lift = ((treatment_value - control_value) / control_value * 100
            if control_value else 0)
    st.metric("Free Delivery Night Order Lift", f"{lift:.2f}%")

# -------------------- CUSTOMER ANALYTICS -------------------

st.divider()
st.header("📍 City-wise Customer Analytics")

if "city" in customers.columns and "customer_id" in customers.columns:
    customer_analysis = con.execute("""
    WITH night_activity AS (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM launch_orders
        WHERE period = 'Night'
        GROUP BY customer_id
    )
    SELECT
        c.city,
        COUNT(DISTINCT c.customer_id) AS total_customers,
        COUNT(DISTINCT CASE WHEN n.customer_id IS NOT NULL
            THEN c.customer_id END) AS night_active_customers,
        COUNT(DISTINCT CASE WHEN n.night_orders > 1
            THEN c.customer_id END) AS repeat_night_customers,
        ROUND(
            100.0 * COUNT(DISTINCT CASE WHEN n.customer_id IS NOT NULL
                THEN c.customer_id END)
            / NULLIF(COUNT(DISTINCT c.customer_id), 0), 2
        ) AS night_customer_activation_pct
    FROM customers_df c
    LEFT JOIN night_activity n ON c.customer_id = n.customer_id
    GROUP BY c.city
    ORDER BY night_active_customers DESC
    """).df()
    st.dataframe(customer_analysis, use_container_width=True, hide_index=True)
    st.plotly_chart(
        px.bar(customer_analysis, x="city", y="night_active_customers",
               text="night_active_customers",
               title="Night Active Customers by City"),
        use_container_width=True
    )

# -------------------- RIDER ANALYTICS ----------------------

st.divider()
st.header("🚴 City-wise Rider Capacity")

if "city" in riders.columns and "rider_id" in riders.columns:
    rider_analysis = con.execute("""
    WITH night_counts AS (
        SELECT city, COUNT(*) AS night_orders
        FROM launch_orders
        WHERE period = 'Night'
        GROUP BY city
    ),
    rider_counts AS (
        SELECT city, COUNT(DISTINCT rider_id) AS total_riders
        FROM riders_df
        GROUP BY city
    )
    SELECT
        r.city,
        r.total_riders,
        COALESCE(n.night_orders, 0) AS night_orders,
        ROUND(COALESCE(n.night_orders, 0) * 1.0
            / NULLIF(r.total_riders, 0), 2) AS night_orders_per_rider
    FROM rider_counts r
    LEFT JOIN night_counts n ON r.city = n.city
    ORDER BY night_orders_per_rider DESC
    """).df()
    st.dataframe(rider_analysis, use_container_width=True, hide_index=True)
    st.plotly_chart(
        px.bar(rider_analysis, x="city", y="night_orders_per_rider",
               text_auto=".2f", title="Night Orders per Registered Rider"),
        use_container_width=True
    )

# -------------------- HOURLY RIDER COST -------------------

st.divider()
st.header("⏱️ Hourly Rider Cost Analysis")

if {"hour", "rider_cost_per_order"}.issubset(rider_cost.columns):
    hourly_cost = rider_cost[["hour", "rider_cost_per_order"]].copy()
    hourly_cost["period"] = hourly_cost["hour"].apply(
        lambda h: "Night" if 0 <= h < 4 else "Day"
    )
    st.dataframe(hourly_cost, use_container_width=True, hide_index=True)
    st.plotly_chart(
        px.bar(hourly_cost, x="hour", y="rider_cost_per_order",
               color="period", title="Rider Cost per Order by Hour"),
        use_container_width=True
    )

# -------------------- DATA VALIDATION ---------------------

st.divider()
st.header("✅ Dashboard Data Validation")

validation = con.execute(f"""
SELECT
    COUNT(*) AS total_delivered,
    SUM(CASE WHEN ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
        THEN 1 ELSE 0 END) AS delivered_since_launch,
    SUM(CASE WHEN ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
        AND EXTRACT(HOUR FROM ist_time) >= 0
        AND EXTRACT(HOUR FROM ist_time) < 4
        THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN ist_time >= TIMESTAMP '{LAUNCH_DATE} 00:00:00'
        AND EXTRACT(HOUR FROM ist_time) >= 4
        THEN 1 ELSE 0 END) AS day_orders,
    SUM(CASE WHEN ist_time IS NULL THEN 1 ELSE 0 END) AS invalid_timestamps
FROM parsed_orders
WHERE status = 'DELIVERED'
""").df().iloc[0]

city_night_total = int(
    launch_orders.loc[launch_orders["period"] == "Night"].shape[0]
)
experiment_duplicate_count = (
    int(experiments["customer_id"].duplicated().sum())
    if "customer_id" in experiments.columns else 0
)

checks = [
    ("Total delivered orders", 316981, int(validation["total_delivered"])),
    ("Delivered orders since launch", 173726, int(validation["delivered_since_launch"])),
    ("Night orders since launch", 29343, int(validation["night_orders"])),
    ("Day orders since launch", 144383, int(validation["day_orders"])),
    ("City/order total reconciliation", int(validation["night_orders"]), city_night_total),
    ("Invalid delivered timestamps", 0, int(validation["invalid_timestamps"])),
    ("Duplicate experiment assignments", 0, experiment_duplicate_count),
]

validation_df = pd.DataFrame(
    checks, columns=["Validation", "Expected", "Actual"]
)
validation_df["Status"] = validation_df.apply(
    lambda row: "Passed" if row["Expected"] == row["Actual"] else "Failed",
    axis=1
)

st.dataframe(validation_df, use_container_width=True, hide_index=True)
passed = int((validation_df["Status"] == "Passed").sum())
failed = int((validation_df["Status"] == "Failed").sum())
v1, v2 = st.columns(2)
v1.metric("Checks Passed", f"{passed}/{len(validation_df)}")
v2.metric("Checks Failed", str(failed))

if failed == 0:
    st.success("All configured validation checks passed.")
else:
    st.warning("Some validation checks failed. Review the expected and actual values.")

# -------------------- FOOTER / CLEANUP --------------------

con.close()
st.divider()
st.caption(
    "Zippto Night Owl Analytics | Python • Pandas • DuckDB • Streamlit"
)
