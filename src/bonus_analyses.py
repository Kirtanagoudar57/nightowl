"""Phase 8: Bonus Analyses - Daytime Behaviour of Night Users & 4-Week Night Demand Forecast."""

from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sqlalchemy import create_engine, text
from src.database import get_sqlalchemy_url

TABLES_DIR = Path("outputs/tables")
TABLES_DIR.mkdir(parents=True, exist_ok=True)


def analyze_daytime_behaviour_of_night_users(orders: pd.DataFrame, customers: pd.DataFrame):
    post = orders[orders["is_since_launch"]].copy()
    night_cust_ids = set(post.loc[post["is_night"], "customer_id"].unique())

    day_post = post[~post["is_night"]].copy()
    cust_day = day_post.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
    )
    df = customers[["customer_id"]].merge(cust_day, on="customer_id", how="left").fillna({"day_orders": 0, "day_gmv": 0.0})
    df["is_night_user"] = df["customer_id"].isin(night_cust_ids)
    df["day_repeat"] = (df["day_orders"] >= 2).astype(int)

    nu = df[df["is_night_user"]]
    ou = df[~df["is_night_user"]]

    _, p_ord = stats.ttest_ind(nu["day_orders"], ou["day_orders"], equal_var=False)
    _, p_gmv = stats.ttest_ind(nu["day_gmv"], ou["day_gmv"], equal_var=False)

    # AOV on day orders
    day_nu_aov = day_post.loc[day_post["customer_id"].isin(night_cust_ids), "gmv"]
    day_ou_aov = day_post.loc[~day_post["customer_id"].isin(night_cust_ids), "gmv"]

    comp = pd.DataFrame([
        {
            "segment": "Night Users (>=1 night order)",
            "customers": len(nu),
            "day_orders_per_customer": round(nu["day_orders"].mean(), 4),
            "day_gmv_per_customer": round(nu["day_gmv"].mean(), 2),
            "day_aov": round(day_nu_aov.mean(), 2),
            "day_repeat_rate_pct": round(nu["day_repeat"].mean() * 100, 2),
            "p_value_vs_other_orders": round(float(p_ord), 6),
        },
        {
            "segment": "Day-Only / Other Customers",
            "customers": len(ou),
            "day_orders_per_customer": round(ou["day_orders"].mean(), 4),
            "day_gmv_per_customer": round(ou["day_gmv"].mean(), 2),
            "day_aov": round(day_ou_aov.mean(), 2),
            "day_repeat_rate_pct": round(ou["day_repeat"].mean() * 100, 2),
            "p_value_vs_other_orders": round(float(p_gmv), 6),
        },
    ])
    comp.to_csv(TABLES_DIR / "bonus_night_users_daytime.csv", index=False)
    print("\n=== BONUS A: DAYTIME BEHAVIOUR OF NIGHT USERS ===")
    print(comp.to_string(index=False))


def forecast_night_demand(orders: pd.DataFrame):
    night = orders[(orders["is_since_launch"]) & (orders["is_night"])].copy()
    daily = (
        night.groupby("order_date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"))
        .sort_values("order_date_ist")
    )
    daily["order_date_ist"] = pd.to_datetime(daily["order_date_ist"])
    daily = daily.set_index("order_date_ist").asfreq("D", fill_value=0)
    y = daily["night_orders"].astype(float)

    # Train / Validation split: first 42 days (6 weeks) train, last 14 days (2 weeks) test
    train, test = y.iloc[:-14], y.iloc[-14:]

    # Model 1: Seasonal Naive (7-day lag)
    snaive_pred = pd.Series([train.iloc[-7 + (i % 7)] for i in range(len(test))], index=test.index)

    # Model 2: Holt-Winters Exponential Smoothing (additive trend + 7-day seasonality)
    hw_fit = ExponentialSmoothing(train, trend="add", seasonal="add", seasonal_periods=7).fit(optimized=True)
    hw_pred = hw_fit.forecast(len(test))

    # Model 3: 7-day Moving Average by Day-of-Week
    dow_means = train.groupby(train.index.dayofweek).mean()
    dow_pred = pd.Series([dow_means[d] for d in test.index.dayofweek], index=test.index)

    eval_rows = []
    for name, pred in [("Seasonal Naive (7d)", snaive_pred), ("Holt-Winters (Add, 7d)", hw_pred), ("Day-of-Week Mean", dow_pred)]:
        mae = mean_absolute_error(test, pred)
        rmse = np.sqrt(mean_squared_error(test, pred))
        mape = np.mean(np.abs((test - pred) / test)) * 100.0
        eval_rows.append({"model": name, "MAE": round(mae, 2), "RMSE": round(rmse, 2), "MAPE_pct": round(mape, 2)})

    eval_df = pd.DataFrame(eval_rows).sort_values("RMSE")
    eval_df.to_csv(TABLES_DIR / "bonus_forecast_eval.csv", index=False)

    # Fit best model (Holt-Winters on full 56 days) for 28-day (4-week) forecast
    full_hw = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=7).fit(optimized=True)
    fc_mean = full_hw.forecast(28)
    resid_std = float(np.std(full_hw.resid, ddof=1))
    # Growing horizon CI: 1.96 * resid_std * sqrt(1 + h/28)
    h = np.arange(1, 29)
    margin = 1.96 * resid_std * np.sqrt(1 + 0.05 * h)

    hist_df = pd.DataFrame({"date": y.index, "actual_orders": y.values, "forecast_orders": np.nan, "ci_low": np.nan, "ci_high": np.nan, "type": "Historical"})
    fc_df = pd.DataFrame({
        "date": fc_mean.index,
        "actual_orders": np.nan,
        "forecast_orders": np.round(fc_mean.values, 1),
        "ci_low": np.round(np.maximum(0, fc_mean.values - margin), 1),
        "ci_high": np.round(fc_mean.values + margin, 1),
        "type": "Forecast (4 Weeks)",
    })
    combined = pd.concat([hist_df, fc_df], ignore_index=True)
    combined.to_csv(TABLES_DIR / "bonus_night_forecast.csv", index=False)

    print("\n=== BONUS B: 4-WEEK NIGHT DEMAND FORECAST (VALIDATION ON LAST 14 DAYS) ===")
    print(eval_df.to_string(index=False))
    print(f"Next 28 days forecasted total night orders: {fc_mean.sum():,.0f} (avg {fc_mean.mean():.1f}/night)")


def main():
    engine = create_engine(get_sqlalchemy_url())
    with engine.connect() as conn:
        orders = pd.read_sql(text("SELECT * FROM v_delivered_orders_enriched"), conn)
        customers = pd.read_sql(text("SELECT * FROM customers"), conn)

    analyze_daytime_behaviour_of_night_users(orders, customers)
    forecast_night_demand(orders)


if __name__ == "__main__":
    main()
