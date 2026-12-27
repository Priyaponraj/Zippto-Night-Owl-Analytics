# pages/3_Customer_Analytics.py
import streamlit as st
import plotly.express as px
from utils import load_customers, load_orders

st.title("👥 Customer Analytics")
cust = load_customers()
orders = load_orders()

c1, c2, c3 = st.columns(3)
c1.metric("Total Customers", f"{len(cust):,}")
c2.metric("Cities", cust["city"].nunique())
c3.metric("First Signup", str(cust["signup_date"].min().date()))

c1, c2 = st.columns(2)
with c1:
    st.subheader("Customers by City")
    fig = px.bar(cust.groupby("city").size().reset_index(name="customers"),
                 x="city", y="customers", color="city")
    st.plotly_chart(fig, use_container_width=True)
with c2:
    st.subheader("Signups per Month")
    m = cust.groupby("signup_month").size().reset_index(name="signups")
    fig = px.line(m, x="signup_month", y="signups", markers=True)
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Orders per Customer Distribution")
occ = orders.groupby("customer_id").size()
fig = px.histogram(x=occ, nbins=30, labels={"x": "Orders per customer"})
st.plotly_chart(fig, use_container_width=True)

st.metric("Repeat Customer Rate (orders sample)",
          f"{(occ > 1).mean()*100:.1f}%")

st.subheader("Top 20 Customers by GMV")
top = (orders.groupby("customer_id")["gmv"].sum()
             .sort_values(ascending=False).head(20).reset_index())
fig = px.bar(top, x="customer_id", y="gmv", text_auto=".2s")
st.plotly_chart(fig, use_container_width=True)
