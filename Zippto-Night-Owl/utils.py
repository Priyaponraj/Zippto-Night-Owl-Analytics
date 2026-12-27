# utils.py — aligned with Zippto Night Owl business rules
import pandas as pd
import numpy as np
import streamlit as st
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data" / "cleaned"

LAUNCH_DATE = "2026-03-08"
NIGHT_START_HOUR = 0      # 00:00
NIGHT_END_HOUR = 4        # 03:59 (Night Owl window is 4 hours)
GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0


def _parse_dates(series: pd.Series) -> pd.Series:
    """Safely parse dates across Windows/Linux locales and strip timezones."""
    parsed = pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")
    if parsed.dt.tz is not None:
        parsed = parsed.dt.tz_localize(None)
    return parsed


@st.cache_data
def load_orders():
    df = pd.read_csv(DATA_DIR / "orders_clean.csv")
    df["created_at"] = _parse_dates(df["created_at"])
    df["order_date"] = _parse_dates(df["order_date"])
    df["hour"] = df["created_at"].dt.hour
    df["day_of_week"] = df["created_at"].dt.day_name()
    df["month"] = df["created_at"].dt.strftime("%Y-%m")
    df["is_late"] = df["is_late"].astype(bool)
    df["is_refund"] = df["is_refund"].astype(bool)
    df["status_clean"] = df["status"].astype(str).str.upper().str.strip()
    df["period"] = np.where(
        (df["hour"] >= NIGHT_START_HOUR) & (df["hour"] < NIGHT_END_HOUR),
        "Night", "Day"
    )
    return df


@st.cache_data
def load_customers():
    df = pd.read_csv(DATA_DIR / "customers_cleaned.csv")
    df["signup_date"] = _parse_dates(df["signup_date"])
    df["signup_month"] = df["signup_date"].dt.strftime("%Y-%m")
    return df


@st.cache_data
def load_stores():
    return pd.read_csv(DATA_DIR / "stores_cleaned.csv")


@st.cache_data
def load_riders():
    return pd.read_csv(DATA_DIR / "riders_cleaned.csv")


@st.cache_data
def load_experiments():
    return pd.read_csv(DATA_DIR / "experiments_assignment_cleaned.csv")


@st.cache_data
def load_rider_cost():
    return pd.read_csv(DATA_DIR / "cost_rider_by_hour_cleaned.csv")


@st.cache_data
def load_enriched():
    orders = load_orders()
    cost = load_rider_cost()
    df = orders.merge(cost, on="hour", how="left")

    df["net_revenue"] = df["gmv"] - df["discount"]
    df["order_contribution"] = (
        GROSS_MARGIN * df["net_revenue"]
        + df["delivery_fee"]
        - df["rider_cost_per_order"].fillna(0)
        - PACKAGING_COST
    )
    df["margin_pct"] = (
        df["order_contribution"] / df["net_revenue"].replace(0, np.nan) * 100
    ).round(2)

    # Only delivered, post-launch orders used for performance metrics
    launch_ts = pd.Timestamp(LAUNCH_DATE)
    df["is_post_launch"] = df["created_at"] >= launch_ts
    df["is_delivered"] = df["status_clean"] == "DELIVERED"

    return df


@st.cache_data
def load_delivered():
    """Delivered orders since LAUNCH_DATE — matches app.py numbers."""
    df = load_enriched()
    return df[df["is_delivered"] & df["is_post_launch"]].copy()


@st.cache_data
def load_city_night_profitability():
    """City-wise night contribution margin incl. fixed store cost."""
    df = load_delivered()
    stores = load_stores()

    night = df[df["period"] == "Night"]
    if night.empty:
        return pd.DataFrame()

    total_nights = (
        df["created_at"].max().normalize() - pd.Timestamp(LAUNCH_DATE)
    ).days + 1

    night_stores = (
        stores.assign(
            enabled=stores["night_enabled"].astype(str).str.strip().str.lower()
            .isin(["true", "1", "yes"])
        )
        .query("enabled")
        .groupby("city")
        .size()
        .rename("enabled_stores")
        .reset_index()
    )

    out = (
        night.groupby("city")
        .agg(
            night_orders=("order_id", "count"),
            order_contribution=("order_contribution", "sum"),
        )
        .reset_index()
        .merge(night_stores, on="city", how="left")
    )
    out["enabled_stores"] = out["enabled_stores"].fillna(0)
    out["night_store_cost"] = (
        out["enabled_stores"] * NIGHT_STORE_COST * total_nights
    )
    out["total_contribution_margin"] = (
        out["order_contribution"] - out["night_store_cost"]
    )
    out["cm_per_night_order"] = (
        out["total_contribution_margin"] / out["night_orders"].replace(0, np.nan)
    ).round(2)
    return out.sort_values("cm_per_night_order")
