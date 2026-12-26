
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Zippto A/B Experiment Analysis",
    page_icon="🧪",
    layout="wide"
)

st.title("🧪 Zippto A/B Experiment Analysis")
st.caption("Free Delivery vs Control Group Performance")

LAUNCH_DATE = pd.Timestamp("2026-09-28")

CURRENT_DIR = Path(__file__).resolve().parent

DATA_DIR_CANDIDATES = [
    CURRENT_DIR.parent / "data" / "cleaned",
    CURRENT_DIR / "data" / "cleaned"
]

DATA_DIR = next(
    (
        folder for folder in DATA_DIR_CANDIDATES
        if (folder / "orders_clean.csv").exists()
    ),
    DATA_DIR_CANDIDATES[0]
)

# --------------------------------------------------
# 2. LOAD DATASETS
# --------------------------------------------------

@st.cache_data
def load_data(data_dir):
    data_path = Path(data_dir)

    orders = pd.read_csv(data_path / "orders_clean.csv")

    experiments = pd.read_csv(
        data_path / "experiments_assignment_cleaned.csv"
    )

    return orders, experiments


try:
    orders, experiments = load_data(str(DATA_DIR))

except FileNotFoundError as e:
    st.error(f"Dataset not found: {e}")
    st.info(
        "Check that orders_clean.csv and "
        "experiments_assignment_cleaned.csv are inside data/cleaned."
    )
    st.stop()

except Exception as e:
    st.error(f"Data loading failed: {e}")
    st.stop()


# --------------------------------------------------
# 3. VALIDATE REQUIRED COLUMNS
# --------------------------------------------------

required_order_columns = {
    "order_id",
    "customer_id",
    "created_at",
    "status"
}

required_experiment_columns = {
    "customer_id",
    "experiment_group"
}

missing_orders = required_order_columns - set(orders.columns)
missing_experiments = required_experiment_columns - set(experiments.columns)

if missing_orders:
    st.error(f"Missing columns in orders_clean.csv: {sorted(missing_orders)}")
    st.stop()

if missing_experiments:
    st.error(
        "Missing columns in experiments_assignment_cleaned.csv: "
        f"{sorted(missing_experiments)}"
    )
    st.stop()


# --------------------------------------------------
# 4. CLEAN ORDER DATA
# --------------------------------------------------

orders = orders.copy()

orders["order_id"] = orders["order_id"].astype("string").str.strip()
orders["customer_id"] = orders["customer_id"].astype("string").str.strip()

orders["status"] = (
    orders["status"]
    .astype("string")
    .str.strip()
    .str.upper()
)

# Cleaned timestamps are already IST.
# Do not convert them from UTC again.
orders["created_at"] = pd.to_datetime(
    orders["created_at"],
    errors="coerce"
)

# Optional test-order exclusion
if "is_test" in orders.columns:
    test_values = (
        orders["is_test"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    orders = orders[
        ~test_values.isin(["true", "1", "yes", "y"])
    ].copy()

# Remove rows with missing essential identifiers
orders = orders.dropna(
    subset=["order_id", "customer_id", "created_at"]
)

orders = orders[
    (orders["order_id"] != "") &
    (orders["customer_id"] != "")
].copy()

# Keep one row per order ID
duplicate_order_rows = orders.duplicated(
    subset=["order_id"]
).sum()

orders = orders.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()

# Filter delivered orders after launch
delivered_orders = orders[
    (orders["status"] == "DELIVERED") &
    (orders["created_at"] >= LAUNCH_DATE)
].copy()

# Night period: 00:00 to before 04:00 IST
delivered_orders["hour"] = delivered_orders["created_at"].dt.hour

night_orders = delivered_orders[
    delivered_orders["hour"].between(0, 3)
].copy()


# --------------------------------------------------
# 5. CLEAN EXPERIMENT ASSIGNMENTS
# --------------------------------------------------

experiments = experiments.copy()

experiments["customer_id"] = (
    experiments["customer_id"]
    .astype("string")
    .str.strip()
)

experiments["experiment_group"] = (
    experiments["experiment_group"]
    .astype("string")
    .str.strip()
    .str.lower()
)

experiments = experiments.dropna(
    subset=["customer_id", "experiment_group"]
)

experiments = experiments[
    (experiments["customer_id"] != "") &
    (experiments["experiment_group"] != "")
].copy()

# Remove exact duplicate assignments
exact_duplicate_assignments = experiments.duplicated().sum()

experiments = experiments.drop_duplicates().copy()

# Identify customers assigned to more than one group
group_counts = (
    experiments.groupby("customer_id")["experiment_group"]
    .nunique()
)

conflicting_customers = group_counts[
    group_counts > 1
].index

# Exclude conflicting assignments to avoid group contamination
experiments = experiments[
    ~experiments["customer_id"].isin(conflicting_customers)
].copy()

# One assignment per customer
experiments = experiments.drop_duplicates(
    subset=["customer_id"],
    keep="first"
).copy()

# Keep only the two expected experiment groups
expected_groups = ["control", "free_delivery"]

experiments = experiments[
    experiments["experiment_group"].isin(expected_groups)
].copy()

if experiments.empty:
    st.error(
        "No valid control or free_delivery assignments were found. "
        "Check the experiment_group values in your assignment dataset."
    )
    st.stop()


# --------------------------------------------------
# 6. COUNT NIGHT ORDERS PER CUSTOMER
# --------------------------------------------------

customer_orders = (
    night_orders.groupby("customer_id")
    .agg(
        night_orders=("order_id", "nunique")
    )
    .reset_index()
)

# Include assigned customers who placed zero night orders
user_results = experiments.merge(
    customer_orders,
    on="customer_id",
    how="left"
)

user_results["night_orders"] = (
    user_results["night_orders"]
    .fillna(0)
    .astype(int)
)

user_results["placed_night_order"] = (
    user_results["night_orders"] > 0
)


# --------------------------------------------------
# 7. EXPERIMENT GROUP RESULTS
# --------------------------------------------------

experiment_results = (
    user_results.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "nunique"),
        customers_with_night_orders=(
            "placed_night_order", "sum"
        ),
        total_night_orders=("night_orders", "sum")
    )
    .reset_index()
)

experiment_results["orders_per_user"] = (
    experiment_results["total_night_orders"] /
    experiment_results["assigned_users"]
)

experiment_results["customer_activity_rate"] = (
    experiment_results["customers_with_night_orders"] /
    experiment_results["assigned_users"] * 100
)

experiment_results = experiment_results.round({
    "orders_per_user": 4,
    "customer_activity_rate": 2
})

# Display group results
st.header("📊 Experiment Group Results")

st.dataframe(
    experiment_results,
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 8. VALIDATE EXPERIMENT GROUPS
# --------------------------------------------------

available_groups = set(experiment_results["experiment_group"])

if not set(expected_groups).issubset(available_groups):
    st.error(
        "Both control and free_delivery groups are required. "
        "One or both groups are missing."
    )
    st.stop()

results = experiment_results.set_index("experiment_group")

control_users = int(results.loc["control", "assigned_users"])
free_users = int(results.loc["free_delivery", "assigned_users"])

control_rate = float(results.loc["control", "orders_per_user"])
free_rate = float(results.loc["free_delivery", "orders_per_user"])

control_activity = float(
    results.loc["control", "customer_activity_rate"]
)

free_activity = float(
    results.loc["free_delivery", "customer_activity_rate"]
)

# --------------------------------------------------
# 9. CALCULATE EXPERIMENT LIFT
# --------------------------------------------------

if control_rate > 0:
    lift = (
        (free_rate - control_rate) /
        control_rate
    ) * 100
else:
    lift = None

activity_lift = free_activity - control_activity

# --------------------------------------------------
# 10. KPI DISPLAY
# --------------------------------------------------

st.divider()
st.subheader("📈 Experiment KPIs")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Control Orders / User",
    f"{control_rate:.4f}"
)

col2.metric(
    "Free Delivery Orders / User",
    f"{free_rate:.4f}"
)

if lift is not None:
    col3.metric(
        "Order Activity Lift",
        f"{lift:+.2f}%"
    )
else:
    col3.metric(
        "Order Activity Lift",
        "N/A"
    )

col4.metric(
    "Free Delivery Users",
    f"{free_users:,}"
)

# --------------------------------------------------
# 11. ORDERS PER USER CHART
# --------------------------------------------------

st.divider()
st.subheader("📊 Night Orders per Assigned User")

fig = px.bar(
    experiment_results,
    x="experiment_group",
    y="orders_per_user",
    color="experiment_group",
    text="orders_per_user",
    title="Night Orders per Assigned User",
    labels={
        "experiment_group": "Experiment Group",
        "orders_per_user": "Orders per User"
    }
)

fig.update_traces(
    texttemplate="%{text:.4f}",
    textposition="outside"
)

fig.update_layout(
    showlegend=False,
    yaxis_title="Night Orders per User",
    xaxis_title="Experiment Group"
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# --------------------------------------------------
# 12. CUSTOMER PARTICIPATION CHART
# --------------------------------------------------

st.subheader("👥 Customers with Night Orders")

fig_users = px.bar(
    experiment_results,
    x="experiment_group",
    y="customers_with_night_orders",
    color="experiment_group",
    text="customers_with_night_orders",
    title="Customers Who Placed Night Orders",
    labels={
        "experiment_group": "Experiment Group",
        "customers_with_night_orders": "Customers"
    }
)

fig_users.update_layout(
    showlegend=False
)

st.plotly_chart(
    fig_users,
    use_container_width=True
)


# --------------------------------------------------
# 13. CUSTOMER ACTIVITY RATE
# --------------------------------------------------

st.subheader("📈 Customer Activity Rate")

fig_activity = px.bar(
    experiment_results,
    x="experiment_group",
    y="customer_activity_rate",
    color="experiment_group",
    text="customer_activity_rate",
    title="Percentage of Assigned Customers Who Ordered",
    labels={
        "experiment_group": "Experiment Group",
        "customer_activity_rate": "Activity Rate (%)"
    }
)

fig_activity.update_traces(
    texttemplate="%{text:.2f}%",
    textposition="outside"
)

fig_activity.update_layout(
    showlegend=False,
    yaxis_title="Activity Rate (%)"
)

st.plotly_chart(
    fig_activity,
    use_container_width=True
)


# --------------------------------------------------
# 14. BUSINESS INSIGHT
# --------------------------------------------------

st.divider()
st.subheader("💡 Business Insight")

if lift is None:
    st.info(
        "The Control group has zero night orders per assigned user. "
        "Relative lift cannot be calculated."
    )

elif lift > 0:
    st.success(
        f"The Free Delivery group recorded {lift:.2f}% higher "
        "night orders per assigned user than the Control group."
    )

elif lift < 0:
    st.warning(
        f"The Free Delivery group recorded {abs(lift):.2f}% lower "
        "night orders per assigned user than the Control group."
    )

else:
    st.info(
        "Both groups recorded the same night orders per assigned user."
    )

st.write(
    f"""
    - Control customer activity rate: **{control_activity:.2f}%**
    - Free Delivery customer activity rate: **{free_activity:.2f}%**
    - Difference in customer activity: **{activity_lift:+.2f} percentage points**
    """
)

# --------------------------------------------------
# 15. DATA VALIDATION
# --------------------------------------------------

st.divider()
st.subheader("🔍 Data Validation")

validation_data = {
    "Metric": [
        "Delivered orders after launch",
        "Night orders (00:00–04:00 IST)",
        "Duplicate order rows removed",
        "Exact duplicate experiment assignments removed",
        "Customers with conflicting group assignments excluded",
        "Final assigned customers",
        "Control group customers",
        "Free Delivery group customers"
    ],
    "Value": [
        f"{len(delivered_orders):,}",
        f"{len(night_orders):,}",
        f"{duplicate_order_rows:,}",
        f"{exact_duplicate_assignments:,}",
        f"{len(conflicting_customers):,}",
        f"{len(user_results):,}",
        f"{control_users:,}",
        f"{free_users:,}"
    ]
}

st.dataframe(
    pd.DataFrame(validation_data),
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 16. METHODOLOGY
# --------------------------------------------------

with st.expander("📘 Understand the A/B Test Methodology"):

    st.markdown(
        """
        **Experiment groups**

        - Control: Customers assigned to the control group.
        - Free Delivery: Customers assigned to the free delivery group.

        **Measurement period**

        - Starts from 28 September 2026.
        - Includes delivered orders only.
        - Night period is 00:00 to before 04:00 IST.

        **Primary metric**

        Night Orders per Assigned User:

        `Total Night Orders / Total Assigned Customers`

        Customers with zero night orders are included in the denominator.

        **Activity lift**

        `((Free Delivery Rate - Control Rate) / Control Rate) × 100`

        This measures the relative difference in night order activity.
        It does not prove that free delivery caused the difference.

        **Important limitation**

        This page does not calculate contribution margin, delivery subsidy
        cost, or statistical significance. Those are needed before making
        a rollout decision.
        """
    )

st.caption(
    "A/B experiment analysis | Zippto Night Owl Analytics"
)
