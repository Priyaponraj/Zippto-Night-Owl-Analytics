# 🦉 Zippto Night Owl Analytics

**Are late-night orders making or losing money?**

Zippto—a 10-minute quick-commerce grocery app—launched a midnight-to-4 AM delivery window (**Night Owl**) across 4 cities (**Bengaluru, Gurugram, Hyderabad, Mumbai**) 8 weeks ago, while randomly waiving the delivery fee for half of users. The CFO thinks nights burn cash; Growth says they build a habit. This project analyzes ~300,000 orders over 16 weeks (along with customer, store, rider, cost, and experiment data) to settle the debate with data.

---

## 🔗 Live Links

* **Live Streamlit Dashboard:** [Zippto Night Owl Analytics](https://zippto-night-owl-analytics-du5pfffv5g365udghm2qnc.streamlit.app/)
* **GitHub Repository:** [Priyaponraj/Zippto-Night-Owl-Analytics](https://github.com/Priyaponraj/Zippto-Night-Owl-Analytics)

---

## 📊 Business Rules & Definitions

| Metric / Rule | Definition |
| :--- | :--- |
| **Night Window** | Orders placed between `00:00` and `03:59` IST (4-hour window) |
| **Day Window** | All other hours (`04:00` – `23:59` IST) |
| **Post-Launch Cutoff** | Orders placed on or after **28 September 2026, 00:00 IST** |
| **Valid Performance Slice** | Cleaned, **`DELIVERED`** orders |
| **Net Revenue** | `GMV − Discount` |
| **Gross Margin** | `22%` of Net Revenue |
| **Packaging Cost** | `₹7.00` per order |
| **Night Store Fixed Cost** | `₹2,300` per night-enabled store per night *(including store-nights with 0 orders)* |
| **Order Contribution** | `(0.22 × Net Revenue) + Delivery Fee − Rider Cost − ₹7` |

---

## ❓ The 12 Business Questions Answered

| # | Business Question | Key Finding / Output |
| :- | :--- | :--- |
| 1 | How many delivered orders are there after cleaning (all 16 weeks)? |  316981 |
| 2 | Net GMV (`GMV − Refunds`) by city since launch, ranked | city
Bengaluru    32123772.0
Mumbai       29164027.0
Gurugram     17017373.0
Hyderabad    16815853.0 |
| 3 | Share of orders since launch that are night orders (%) | *16.89 %* |
| 4 | Average order value (GMV) of night and day orders since launch | *night
False    575.30
True     475.08* |
| 5 | On-time % (delivered within promised minutes) for night and day orders | *night
False    66.58 %
True     80.31%* |
| 6 | Contribution margin per order for night and day orders since launch (incl. fixed store cost) | *night: -21.52 | day: 97.17
   refunds deducted, night: -34.44 | day: 86.76* |
| 7 | Which city has the most negative contribution margin per night order? | *Add city name & ₹* |
| 8 | Night repeat rate (% of night customers with 2+ orders since launch) | *Add %* |
| 9 | Refund rate (refunded GMV as % of GMV) for night and day orders | *Add Night vs. Day %* |
| 10 | How many duplicate order rows did you remove? | *Add count* |
| 11 | How many raw rows have timestamps in UTC? | *Add count* |
| 12 | Free-delivery experiment: night orders per user (treatment vs. control) & % lift | *Add values & lift %* |

---
❓ The 12 Business Questions

#

Business Question

Result

1

How many delivered orders remain after cleaning?

316981

2

What is net GMV by city since launch, ranked?

city 
Bengaluru    32123772.0 
Mumbai       29164027.0 
Gurugram     17017373.0 Hyderabad    16815853.0

3

What percentage of orders since launch are night orders?

Pending

4

What is the average order value for night vs. day?

Pending

5

What is the on-time delivery percentage for night vs. day?

Pending

6

What is contribution margin per order for night vs. day?

Pending

7

Which city has the most negative night contribution margin?

Pending

8

What percentage of night customers place at least two night orders?

Pending

9

What is the refund rate for night vs. day?

Pending

10

How many duplicate order rows were removed?

Pending

11

How many raw rows contain UTC timestamps?

Pending

12

What is the free-delivery experiment's impact on night orders per assigned user?

Pending
## 🗂️ Project Structure

```text
Zippto-Night-Owl-Analytics/
├── README.md
└── Zippto-Night-Owl/
    ├── app.py                              # Main Streamlit entry point & overview KPIs
    ├── utils.py                            # Data loader, cleaning rules & contribution math
    ├── requirements.txt                    # Python dependencies
    ├── data/
    │   └── cleaned/
    │       ├── orders_clean.csv
    │       ├── customers_cleaned.csv
    │       ├── stores_cleaned.csv
    │       ├── riders_cleaned.csv
    │       ├── experiments_assignment_cleaned.csv
    │       └── cost_rider_by_hour_cleaned.csv
    └── pages/
        ├── Business Recommendations.py
        ├── City Performance.py
        ├── Customer Analytics.py
        ├── Delivery Performance.py
        ├── Free Delivery Experiment.py
        ├── Night vs Day Performance.py
        ├── Profitability Analysis.py
        ├── Refund Analysis.py
        └── Rider Analytics.py


📑 Dashboard Pages
Overview (app.py) – Headline KPIs, launch timeline, and high-level Night vs. Day comparison.

Night vs Day Performance – Order volume share, AOV, delivery speed, and peak-hour trends.

Profitability Analysis – Unit economics, order contribution waterfall, and fixed night store cost impact.

City Performance – City-wise Net GMV, order mix, and night contribution margin across Bengaluru, Gurugram, Hyderabad, and Mumbai.

Free Delivery Experiment – A/B test evaluation comparing treatment vs. control night orders per user and lift %.

Customer Analytics – Repeat ordering behavior, retention cohorts, and habit formation.

Delivery Performance – On-time % vs. promised minutes and delay patterns.

Refund Analysis – Refund rates and refunded GMV share across night and day orders.

Rider Analytics – Active riders (238), average orders per rider, hourly rider cost, and top-rider late %.

Business Recommendations – Executive summary and actionable CFO recommendations.

🛠️ Tech Stack
Language: Python 3.10+

Data Cleaning & Analysis: Pandas, NumPy, Jupyter Notebook

Visualization & App: Streamlit, Plotly

Deployment: Streamlit Community Cloud

🚀 Run the Project Locally

1. Clone the repository

git clone https://github.com/Priyaponraj/Zippto-Night-Owl-Analytics.git

2. Navigate to the project directory

cd Zippto-Night-Owl-Analytics

3. Create a virtual environment

python -m venv venv

4. Activate the environment

Windows:

venv\Scripts\activate

5. Install dependencies

pip install -r requirements.txt

6. Launch the dashboard

streamlit run app.py

📌 Expected Business Outcomes

The analysis is designed to help Zippto:

Identify whether late-night operations are financially sustainable.

Understand city-level profitability differences.

Improve night-time delivery efficiency.

Identify customer retention opportunities.

Evaluate whether free delivery increases order activity.

Optimize store and rider operating costs.

Make evidence-based decisions about Night Owl expansion.

👤 Author
Priya Darshini P
