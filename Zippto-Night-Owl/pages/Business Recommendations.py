
import streamlit as st
import pandas as pd

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Business Recommendations",
    page_icon="🎯",
    layout="wide"
)

st.title("🎯 Business Recommendations")
st.caption(
    "Zippto Night Owl | Executive Summary & Strategic Action Plan"
)

# --------------------------------------------------
# 2. EXECUTIVE SUMMARY
# --------------------------------------------------

st.header("1. Executive Summary")

st.write("""
Zippto's Night Owl service shows meaningful customer demand
and repeat purchasing behavior. However, the earlier analysis
indicates that night-time operations face profitability challenges
compared with daytime operations.

The business should focus on improving unit economics, reducing
refunds, optimizing rider and store utilization, and evaluating
promotional effectiveness before expanding night operations.
""")

st.info(
    "**Strategic Decision:** Continue Night Owl operations selectively "
    "while improving profitability and service quality."
)

# --------------------------------------------------
# 3. KEY BUSINESS FINDINGS
# --------------------------------------------------

st.divider()
st.header("2. Key Business Findings")

st.warning(
    "The figures below are provisional reference results from "
    "earlier analysis. Reconcile them with the final validated "
    "dashboard before presenting them as confirmed results."
)

# Provisional reference values
col1, col2, col3, col4 = st.columns(4)

col1.metric("Night Orders", "29,343")
col2.metric("Night Order Share", "16.89%")
col3.metric("Repeat Customer Rate", "85.72%")
col4.metric("Observed Experiment Lift", "14.86%")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Night CM / Order", "To validate")
col2.metric("Day CM / Order", "₹97.17")
col3.metric("Night Refund Rate", "2.72%")
col4.metric("Day Refund Rate", "1.81%")

st.caption(
    "Night contribution margin per order is intentionally left "
    "unconfirmed because earlier calculations produced different "
    "values. Use the final Profitability Analysis result."
)

# --------------------------------------------------
# 4. CITY-WISE STRATEGY
# --------------------------------------------------

st.divider()
st.header("3. City-Wise Recommendations")

city_recommendations = {
    "Bengaluru": [
        "Monitor contribution margin per night order.",
        "Improve order density per night-enabled store.",
        "Optimize rider allocation during low-demand hours.",
        "Expand only after sustainable unit economics are achieved."
    ],
    "Mumbai": [
        "Improve order density and delivery coverage.",
        "Monitor refund rates and delivery performance.",
        "Review store utilization.",
        "Track contribution margin before increasing capacity."
    ],
    "Hyderabad": [
        "Review night store operating costs.",
        "Evaluate demand at individual stores.",
        "Optimize staffing and rider allocation.",
        "Consider consolidating persistently low-demand operations."
    ],
    "Gurugram": [
        "Review low-performing store operations.",
        "Improve order volume per operating store.",
        "Evaluate the business case for night operating hours.",
        "Reduce avoidable fixed operating costs."
    ]
}

for city, recommendations in city_recommendations.items():
    with st.expander(city, expanded=(city == "Bengaluru")):
        for recommendation in recommendations:
            st.write(f"- {recommendation}")

st.caption(
    "These are proposed actions based on the earlier city-level "
    "analysis. Validate current city performance before implementation."
)

# --------------------------------------------------
# 5. PROFITABILITY STRATEGY
# --------------------------------------------------

st.divider()
st.header("4. Profitability Improvement")

st.write("""
Recommended actions:

- Optimize rider allocation based on hourly demand.
- Increase order density per night-enabled store.
- Review fixed store operating costs.
- Reduce excessive promotional discounts.
- Evaluate delivery fees and minimum order values.
- Monitor contribution margin per order and total night contribution.
- Review zero-order operating nights to identify unused capacity.
""")

st.warning(
    "Increasing order volume alone does not guarantee profitability. "
    "Additional orders must generate enough contribution to cover "
    "variable and fixed operating costs."
)

# --------------------------------------------------
# 6. CUSTOMER RETENTION
# --------------------------------------------------

st.divider()
st.header("5. Customer Retention Strategy")

st.write("""
- Identify high-frequency night customers.
- Introduce targeted loyalty campaigns.
- Personalize offers using customer purchase behavior.
- Improve delivery reliability.
- Encourage repeat purchases without excessive discounts.
- Monitor repeat customer rate and orders per customer.
""")

# --------------------------------------------------
# 7. REFUND REDUCTION
# --------------------------------------------------

st.divider()
st.header("6. Refund Reduction Strategy")

st.write("""
- Investigate the root causes of night-time refunds.
- Improve inventory accuracy.
- Strengthen order verification and packaging checks.
- Monitor refund rates by city and store.
- Review delivery delays and customer complaints.
- Track refund GMV as a percentage of GMV.
""")

st.caption(
    "Refund reasons are not available in the current order schema. "
    "These are investigation areas, not confirmed causes."
)

# --------------------------------------------------
# 8. FREE DELIVERY EXPERIMENT
# --------------------------------------------------

st.divider()
st.header("7. Free Delivery Experiment")

col1, col2, col3 = st.columns(3)

col1.metric("Control Orders / User", "0.6501")
col2.metric("Free Delivery Orders / User", "0.7467")
col3.metric("Observed Relative Lift", "+14.86%")

st.write("""
The earlier experiment analysis showed higher night orders per
assigned customer in the Free Delivery group than in the Control group.

This is an observed difference in order activity. It does not
by itself establish causality, incremental profit, or statistical
significance.
""")

st.subheader("Recommendations")

st.write("""
- Calculate incremental contribution margin.
- Measure the cost of waived delivery fees.
- Test targeted Free Delivery campaigns.
- Check statistical significance and experiment quality.
- Compare customer acquisition and retention outcomes.
- Avoid permanent Free Delivery until profitability is validated.
""")

# --------------------------------------------------
# 9. STRATEGIC ACTION PLAN
# --------------------------------------------------

st.divider()
st.header("8. Strategic Action Plan")

action_plan = [
    {
        "Timeline": "0–30 Days",
        "Priority": "High",
        "Action": "Validate night contribution margin and operating costs"
    },
    {
        "Timeline": "0–30 Days",
        "Priority": "High",
        "Action": "Investigate refunds and delivery performance"
    },
    {
        "Timeline": "0–30 Days",
        "Priority": "High",
        "Action": "Review night store and rider allocation"
    },
    {
        "Timeline": "30–60 Days",
        "Priority": "Medium",
        "Action": "Test targeted promotions and retention campaigns"
    },
    {
        "Timeline": "60–90 Days",
        "Priority": "Medium",
        "Action": "Evaluate city-level profitability and store utilization"
    },
    {
        "Timeline": "After 90 Days",
        "Priority": "Conditional",
        "Action": "Consider expansion if unit economics are sustainable"
    }
]

st.dataframe(
    pd.DataFrame(action_plan),
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 10. KPI MONITORING
# --------------------------------------------------

st.divider()
st.header("9. Recommended KPI Targets")

targets = [
    {
        "KPI": "Night Contribution Margin / Order",
        "Baseline": "To validate",
        "Proposed Target": "₹0 or above"
    },
    {
        "KPI": "Night GMV Refund Rate",
        "Baseline": "2.72% (provisional)",
        "Proposed Target": "Below 2%"
    },
    {
        "KPI": "Repeat Customer Rate",
        "Baseline": "85.72% (provisional)",
        "Proposed Target": "Maintain above 85%"
    },
    {
        "KPI": "On-Time Delivery Rate",
        "Baseline": "See Delivery Performance",
        "Proposed Target": "Above 95%"
    }
]

st.dataframe(
    pd.DataFrame(targets),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Targets are proposed business goals, not achieved results. "
    "Review them against operational feasibility and business priorities."
)

# --------------------------------------------------
# 11. FINAL BUSINESS DECISION
# --------------------------------------------------

st.divider()
st.header("10. Final Business Decision")

st.success("Recommendation: Optimize before expanding.")

st.write("""
Zippto should continue its Night Owl service selectively.

The immediate priorities should be:

1. Improve night-time contribution margin.
2. Reduce refund rates.
3. Optimize store and rider utilization.
4. Retain valuable night-time customers.
5. Evaluate Free Delivery based on incremental profitability.

Future expansion should depend on sustainable unit economics,
reliable delivery performance, and demonstrated customer demand.
""")

st.divider()

st.caption(
    "Zippto Night Owl Analytics | Business Decision Support"
)
