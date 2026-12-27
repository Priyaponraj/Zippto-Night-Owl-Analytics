# [🦉 Zippto Night Owl Analytics](https://placement.acciojob.com/aiopen/?utm_source=email&utm_medium=clevertap&utm_campaign=iao_r2_deadline_tomorrow_26dec&utm_content=main_cta)

**Are late-night orders making or losing money?** 

Zippto—a 10-minute quick-commerce grocery app—launched a midnight-to-4 AM delivery window (**Night Owl**) across 4 cities (**Bengaluru, Gurugram, Hyderabad, Mumbai**) 8 weeks ago, while randomly waiving the delivery fee for half of users. The CFO thinks nights burn cash; Growth says they build a habit. This project analyzes ~300,000 orders over 16 weeks (along with customer, store, rider, cost, and experiment data) to settle the debate with data.

---

## 🔗 Live Links

* **Live Streamlit Dashboard:** [Zippto Night Owl Analytics](https://zippto-night-owl-analytics-du5pfffv5g365udghm2qnc.streamlit.app/)
* **CFO MEMO:** [Zippto Night Owl Analytics CFO MEMO](https://drive.google.com/file/d/1hq6S9zu0gAKeudWR6RpgGpygtVgFrN49/view?usp=sharing)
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

### [📊 Business Question ](https://github.com/Priyaponraj/Zippto-Night-Owl-Analytics/blob/main/Zippto-Night-Owl/zippto_order_clean_night_analysis.ipynb)

1. How many delivered orders are there after cleaning (all 16 weeks)? 
2. Net GMV (`GMV − Refunds`) by city since launch, ranked 
3. Share of orders since launch that are night orders (%) 
4. Average order value (GMV) of night and day orders since launch 
5. On-time % (delivered within promised minutes) for night and day orders 
6. Contribution margin per order for night and day orders since launch (incl. fixed store cost)
7. Which city has the most negative contribution margin per night order? 
8. Night repeat rate (% of night customers with 2+ orders since launch)
9. Refund rate (refunded GMV as % of GMV) for night and day orders 
10. How many duplicate order rows did you remove? 
11. How many raw rows have timestamps in UTC? 
12. Free-delivery experiment: night orders per user (treatment vs. control) & % lift

---

## 🗂️ Project Structure

```text
Zippto-Night-Owl-Analytics/
├── README.md
└── Zippto-Night-Owl/
    ├── zippto_clean_dataset.ipynb
    ├── zippto_order_clean_night_analysis.ipynb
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
```
## 📑 Dashboard Pages

1. Overview (app.py) – Headline KPIs, launch timeline, and high-level Night vs. Day comparison.

2. Night vs Day Performance – Order volume share, AOV, delivery speed, and peak-hour trends.

3. Profitability Analysis – Unit economics, order contribution waterfall, and fixed night store cost impact.

4. City Performance – City-wise Net GMV, order mix, and night contribution margin across Bengaluru, Gurugram, Hyderabad, and Mumbai.

5. Free Delivery Experiment – A/B test evaluation comparing treatment vs. control night orders per user and lift %.

6. Customer Analytics – Repeat ordering behavior, retention cohorts, and habit formation.

7. Delivery Performance – On-time % vs. promised minutes and delay patterns.

8. Refund Analysis – Refund rates and refunded GMV share across night and day orders.

9. Rider Analytics – Active riders (238), average orders per rider, hourly rider cost, and top-rider late %.

10. Business Recommendations – Executive summary and actionable CFO recommendations.


## 🛠️ Tech Stack

Language: Python 3.10+

Data Cleaning & Analysis: Pandas, NumPy, Jupyter Notebook

Visualization & App: Streamlit, Plotly

Deployment: Streamlit Community Cloud


## 🚀 Run Locally
Bash
1. Clone the repository
git clone [https://github.com/Priyaponraj/Zippto-Night-Owl-Analytics.git](https://github.com/Priyaponraj/Zippto-Night-Owl-Analytics.git)


cd Zippto-Night-Owl-Analytics/Zippto-Night-Owl

 3. Install dependencies
pip install -r requirements.txt

4. Launch the Streamlit app
streamlit run app.py


## 👤 Author
Priya Darshini P

* **GitHub:** [GitHub](https://github.com/Priyaponraj)
* **LinkedIn:** [LinkedIn](https://www.linkedin.com/in/priyadarshiniponraj15)
