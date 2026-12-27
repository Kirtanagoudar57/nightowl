"""Phase 5: Unit Economics Analysis for Zippto Night Owl."""

from pathlib import Path
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import plotly.graph_objects as go
import plotly.express as px
from src.database import get_sqlalchemy_url

TABLES_DIR = Path("outputs/tables")
CHARTS_DIR = Path("outputs/charts")
TABLES_DIR.mkdir(parents=True, exist_ok=True)
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

NIGHT_STORE_COST_PER_NIGHT = 2300.0
LAUNCH_START = pd.Timestamp("2026-09-28")
LAUNCH_END = pd.Timestamp("2026-11-22")
N_LAUNCH_NIGHTS = (LAUNCH_END - LAUNCH_START).days + 1  # 56 nights


def compute_unit_economics():
    engine = create_engine(get_sqlalchemy_url())
    with engine.connect() as conn:
        orders = pd.read_sql(
            text("SELECT * FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE"),
            conn,
        )
        stores = pd.read_sql(text("SELECT * FROM stores"), conn)

    n_night_stores = int((stores["night_enabled"] == True).sum())
    total_night_store_cost = n_night_stores * N_LAUNCH_NIGHTS * NIGHT_STORE_COST_PER_NIGHT

    def agg_ue(df: pd.DataFrame, group_cols: list[str], store_cost_series: pd.Series | float = 0.0) -> pd.DataFrame:
        g = (
            df.groupby(group_cols, as_index=False)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                discounts=("discount", "sum"),
                delivery_fee=("delivery_fee", "sum"),
                net_revenue=("net_revenue", "sum"),
                rider_cost=("rider_cost_per_order", "sum"),
                packaging_cost=("packaging_cost_per_order", "sum"),
                refunded_gmv=("refunded_gmv", "sum"),
            )
        )
        if isinstance(store_cost_series, pd.Series):
            g["night_store_cost"] = store_cost_series.values
        else:
            g["night_store_cost"] = store_cost_series
        g["total_contribution"] = g["net_revenue"] - g["rider_cost"] - g["packaging_cost"] - g["night_store_cost"]
        g["contribution_per_order"] = g["total_contribution"] / g["orders"]
        g["contribution_margin_pct"] = (g["total_contribution"] / g["net_revenue"]) * 100.0
        g["aov"] = g["gmv"] / g["orders"]
        return g

    # 1. Night vs Day
    nvd = agg_ue(orders, ["is_night"])
    nvd["time_band"] = np.where(nvd["is_night"], "Night (00-04)", "Day (04-24)")
    nvd["night_store_cost"] = np.where(nvd["is_night"], total_night_store_cost, 0.0)
    nvd["total_contribution"] = nvd["net_revenue"] - nvd["rider_cost"] - nvd["packaging_cost"] - nvd["night_store_cost"]
    nvd["contribution_per_order"] = nvd["total_contribution"] / nvd["orders"]
    nvd["contribution_margin_pct"] = (nvd["total_contribution"] / nvd["net_revenue"]) * 100.0
    nvd.to_csv(TABLES_DIR / "ue_night_vs_day.csv", index=False)

    # 2. By Hour (allocate night store cost across night hours proportional to night orders, or show variable + allocated fixed)
    night_orders_total = int((orders["is_night"]).sum())
    by_hour = agg_ue(orders, ["order_hour_ist"])
    by_hour["is_night"] = by_hour["order_hour_ist"] < 4
    by_hour["night_store_cost"] = np.where(
        by_hour["is_night"],
        total_night_store_cost * (by_hour["orders"] / night_orders_total),
        0.0,
    )
    by_hour["total_contribution"] = by_hour["net_revenue"] - by_hour["rider_cost"] - by_hour["packaging_cost"] - by_hour["night_store_cost"]
    by_hour["contribution_per_order"] = by_hour["total_contribution"] / by_hour["orders"]
    by_hour["contribution_margin_pct"] = (by_hour["total_contribution"] / by_hour["net_revenue"]) * 100.0
    by_hour.to_csv(TABLES_DIR / "ue_by_hour.csv", index=False)

    # 3. Night-only by City (exact store-night cost per city: 4 night stores * 56 nights * 2300)
    night_df = orders[orders["is_night"]].copy()
    city_night_stores = stores[stores["night_enabled"]].groupby("city")["store_id"].count().to_dict()
    by_city_night = agg_ue(night_df, ["city"])
    by_city_night["night_enabled_stores"] = by_city_night["city"].map(city_night_stores)
    by_city_night["store_nights"] = by_city_night["night_enabled_stores"] * N_LAUNCH_NIGHTS
    by_city_night["night_store_cost"] = by_city_night["store_nights"] * NIGHT_STORE_COST_PER_NIGHT
    by_city_night["orders_per_store_night"] = by_city_night["orders"] / by_city_night["store_nights"]
    by_city_night["total_contribution"] = (
        by_city_night["net_revenue"] - by_city_night["rider_cost"] - by_city_night["packaging_cost"] - by_city_night["night_store_cost"]
    )
    by_city_night["contribution_per_order"] = by_city_night["total_contribution"] / by_city_night["orders"]
    by_city_night["contribution_margin_pct"] = (by_city_night["total_contribution"] / by_city_night["net_revenue"]) * 100.0
    by_city_night = by_city_night.sort_values("contribution_per_order", ascending=True)
    by_city_night.to_csv(TABLES_DIR / "ue_night_by_city.csv", index=False)

    # 4. Night-only by Store (exact 56 store-nights per night-enabled store, including 0-order store-nights)
    night_stores = stores[stores["night_enabled"]].copy()
    by_store_night = night_stores.merge(
        agg_ue(night_df, ["store_id"]),
        on="store_id",
        how="left",
    ).fillna({"orders": 0, "gmv": 0, "discounts": 0, "delivery_fee": 0, "net_revenue": 0, "rider_cost": 0, "packaging_cost": 0, "refunded_gmv": 0})
    by_store_night["store_nights"] = N_LAUNCH_NIGHTS
    by_store_night["night_store_cost"] = N_LAUNCH_NIGHTS * NIGHT_STORE_COST_PER_NIGHT
    by_store_night["orders_per_store_night"] = by_store_night["orders"] / N_LAUNCH_NIGHTS
    by_store_night["total_contribution"] = (
        by_store_night["net_revenue"] - by_store_night["rider_cost"] - by_store_night["packaging_cost"] - by_store_night["night_store_cost"]
    )
    by_store_night["contribution_per_order"] = np.where(
        by_store_night["orders"] > 0,
        by_store_night["total_contribution"] / by_store_night["orders"],
        np.nan,
    )
    by_store_night["contribution_margin_pct"] = np.where(
        by_store_night["net_revenue"] > 0,
        (by_store_night["total_contribution"] / by_store_night["net_revenue"]) * 100.0,
        np.nan,
    )
    by_store_night = by_store_night.sort_values("total_contribution", ascending=True)
    by_store_night.to_csv(TABLES_DIR / "ue_night_by_store.csv", index=False)

    # 5. Night-only by Week (Weeks 9-16: 7 nights per week * 16 stores = 112 store-nights/week)
    by_week_night = agg_ue(night_df, ["week_num"])
    by_week_night["night_store_cost"] = n_night_stores * 7 * NIGHT_STORE_COST_PER_NIGHT
    by_week_night["total_contribution"] = (
        by_week_night["net_revenue"] - by_week_night["rider_cost"] - by_week_night["packaging_cost"] - by_week_night["night_store_cost"]
    )
    by_week_night["contribution_per_order"] = by_week_night["total_contribution"] / by_week_night["orders"]
    by_week_night["contribution_margin_pct"] = (by_week_night["total_contribution"] / by_week_night["net_revenue"]) * 100.0
    by_week_night.to_csv(TABLES_DIR / "ue_night_by_week.csv", index=False)

    # 6. Night-only by Experiment Group (store cost allocated proportionally to night orders)
    by_exp_night = agg_ue(night_df, ["experiment_group"])
    by_exp_night["night_store_cost"] = total_night_store_cost * (by_exp_night["orders"] / night_orders_total)
    by_exp_night["total_contribution"] = (
        by_exp_night["net_revenue"] - by_exp_night["rider_cost"] - by_exp_night["packaging_cost"] - by_exp_night["night_store_cost"]
    )
    by_exp_night["contribution_per_order"] = by_exp_night["total_contribution"] / by_exp_night["orders"]
    by_exp_night["contribution_margin_pct"] = (by_exp_night["total_contribution"] / by_exp_night["net_revenue"]) * 100.0
    by_exp_night.to_csv(TABLES_DIR / "ue_night_by_experiment.csv", index=False)

    # 7. City x Hour heatmap (variable contribution per order, and with store-night allocation for night hours)
    city_hour = agg_ue(orders, ["city", "order_hour_ist"])
    city_night_totals = night_df.groupby("city")["order_id"].count().to_dict()
    city_hour["night_store_cost"] = np.where(
        city_hour["order_hour_ist"] < 4,
        city_hour["city"].map(city_night_stores) * N_LAUNCH_NIGHTS * NIGHT_STORE_COST_PER_NIGHT
        * (city_hour["orders"] / city_hour["city"].map(city_night_totals)),
        0.0,
    )
    city_hour["total_contribution"] = (
        city_hour["net_revenue"] - city_hour["rider_cost"] - city_hour["packaging_cost"] - city_hour["night_store_cost"]
    )
    city_hour["contribution_per_order"] = city_hour["total_contribution"] / city_hour["orders"]
    city_hour.to_csv(TABLES_DIR / "ue_city_by_hour.csv", index=False)

    # Generate Night Waterfall Chart
    nr = nvd.loc[nvd["is_night"]].iloc[0]
    fig_wf = go.Figure(go.Waterfall(
        name="Night Unit Economics",
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "total"],
        x=["Net Revenue<br>(22%*(GMV-Disc)+DelFee)", "Rider Cost<br>(₹58/order)", "Packaging Cost<br>(₹7/order)", "Night Store Cost<br>(896 store-nights)", "Total Night<br>Contribution"],
        textposition="outside",
        text=[f"₹{nr['net_revenue']/1e5:.2f}L", f"-₹{nr['rider_cost']/1e5:.2f}L", f"-₹{nr['packaging_cost']/1e5:.2f}L", f"-₹{nr['night_store_cost']/1e5:.2f}L", f"₹{nr['total_contribution']/1e5:.2f}L"],
        y=[nr["net_revenue"], -nr["rider_cost"], -nr["packaging_cost"], -nr["night_store_cost"], 0],
        connector={"line": {"color": "rgb(63, 63, 63)"}},
    ))
    fig_wf.update_layout(title="Night Operations (00:00–04:00 IST) Revenue-to-Contribution Waterfall (Since Launch)", yaxis_title="INR (₹)", template="plotly_white")
    fig_wf.write_html(CHARTS_DIR / "night_waterfall.html")

    print("=== UNIT ECONOMICS: NIGHT VS DAY ===")
    print(nvd[["time_band", "orders", "gmv", "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "total_contribution", "contribution_per_order", "contribution_margin_pct"]].to_string(index=False))
    print("\n=== UNIT ECONOMICS: NIGHT BY CITY ===")
    print(by_city_night[["city", "orders", "orders_per_store_night", "net_revenue", "night_store_cost", "total_contribution", "contribution_per_order"]].to_string(index=False))
    print("\n=== UNIT ECONOMICS: NIGHT BY STORE (TOP & BOTTOM) ===")
    print(by_store_night[["store_id", "city", "orders", "orders_per_store_night", "total_contribution", "contribution_per_order"]].to_string(index=False))
    print("\n=== UNIT ECONOMICS: NIGHT BY WEEK ===")
    print(by_week_night[["week_num", "orders", "net_revenue", "total_contribution", "contribution_per_order"]].to_string(index=False))


if __name__ == "__main__":
    compute_unit_economics()
