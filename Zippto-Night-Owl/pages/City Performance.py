# pages/1_Business_Recommendations.py
import streamlit as st
import pandas as pd
from utils import load_enriched

st.title("💡 Business Recommendations")
st.caption("Auto-generated insights from the current dataset.")

df = load_enriched()
recs = []

# 1) Late hotspot
late_city = df.groupby("city")["is_late"].mean().sort_values(ascending=False)
if len(late_city) and late_city.iloc[0] > 0.15:
    recs.append(("🚚 Delivery SLA",
                 f"{late_city.index[0]} has the highest late rate "
                 f"({late_city.iloc[0]*100:.1f}%). Consider capacity or SLA revision."))

# 2) Refund hotspot
ref_city = df.groupby("city")["is_refund"].mean().sort_values(ascending=False)
if len(ref_city) and ref_city.iloc[0] > 0.05:
    recs.append(("💰 Refund Hotspot",
                 f"{ref_city.index[0]} refund rate is {ref_city.iloc[0]*100:.1f}%."))

# 3) Night vs day margin
night = df[df["hour"].isin([22, 23, 0, 1, 2, 3, 4, 5])]
day = df[~df["hour"].isin([22, 23, 0, 1, 2, 3, 4, 5])]
if len(night) and len(day):
    if night["margin_pct"].mean() < day["margin_pct"].mean():
        recs.append(("🌙 Night Operations",
                     f"Night margin {night['margin_pct'].mean():.1f}% < "
                     f"day margin {day['margin_pct'].mean():.1f}%. "
                     "Higher rider cost overnight."))

# 4) Discount effectiveness
disc = df[df["discount"] > 0]
nondisc = df[df["discount"] == 0]
if len(disc) and len(nondisc) and disc["gmv"].mean() > nondisc["gmv"].mean() * 1.1:
    recs.append(("🏷️ Promotions",
                 f"Discounted AOV ₹{disc['gmv'].mean():.0f} vs "
                 f"₹{nondisc['gmv'].mean():.0f} non-discounted. "
                 "Promotions lift basket size."))

# 5) Peak hour
peak_hour = df.groupby("hour").size().idxmax()
recs.append(("⏰ Peak Hour",
             f"Highest volume at {peak_hour}:00. Ensure rider coverage."))

# 6) Worst hour for lateness
ot_hour = df.groupby("hour")["is_late"].mean()
if ot_hour.max() > 0.15:
    recs.append(("📉 Late Hours",
                 f"Late rate peaks at hour {ot_hour.idxmax()} "
                 f"({ot_hour.max()*100:.1f}%)."))

# 7) Source system refunds
src = df.groupby("source_system")["is_refund"].mean()
if src.max() > 0.05:
    recs.append(("🔌 Source System",
                 f"{src.idxmax()} refund rate {src.max()*100:.1f}%. "
                 "Review integration quality."))

st.subheader("Actionable Insights")
for title, text in recs:
    st.markdown(f"**{title}** — {text}")

st.divider()
st.subheader("Recommendation Matrix")
if recs:
    st.dataframe(pd.DataFrame(recs, columns=["Area", "Recommendation"]),
                 use_container_width=True, hide_index=True)
else:
    st.info("No strong signals detected.")
