"""Phase 2: Reproducible Data Cleaning Pipeline for Zippto Night Owl."""

import json
import logging
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
REPORT_DIR = Path("data/reports")
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(REPORT_DIR / "cleaning.log", mode="w", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

LAUNCH_TS_IST = pd.Timestamp("2026-09-28 00:00:00")

CITY_MAPPING = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def standardize_city(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().map(CITY_MAPPING)


def clean_data():
    logger.info("Starting Zippto Night Owl data cleaning pipeline...")
    dq_rows = []

    # 1. Load raw data
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers_raw = pd.read_csv(RAW_DIR / "customers.csv")
    stores_raw = pd.read_csv(RAW_DIR / "stores.csv")
    riders_raw = pd.read_csv(RAW_DIR / "riders.csv")
    exp_raw = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_cost_raw = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    n_raw = len(orders_raw)
    logger.info(f"Loaded raw orders: {n_raw:,} rows")

    df = orders_raw.copy()

    # 2. City standardization (preserve original city)
    df["city_raw"] = df["city"]
    df["city"] = standardize_city(df["city_raw"])
    unmapped = df["city"].isna().sum()
    if unmapped > 0:
        raise ValueError(f"Found {unmapped} unmapped city values!")
    n_city_fixed = int((df["city_raw"] != df["city"]).sum())
    logger.info(f"City standardization: {n_city_fixed:,} rows standardized to canonical city names.")
    dq_rows.append({
        "Issue": "Inconsistent city spellings",
        "Rows Before": n_raw,
        "Rows Affected": n_city_fixed,
        "Fix Applied": "Mapped 13 raw variants (e.g. BLR, Bangalore, Bombay, Gurgaon, Hyd, lowercase/trailing spaces) to 4 canonical cities",
        "Rows After": n_raw,
    })

    # Build city_mapping table
    city_map_df = (
        df.groupby(["city_raw", "city"], as_index=False)
        .size()
        .rename(columns={"city_raw": "original_city", "city": "cleaned_city", "size": "raw_row_count"})
        .sort_values(["cleaned_city", "raw_row_count"], ascending=[True, False])
    )
    city_map_df.to_csv(PROCESSED_DIR / "city_mapping.csv", index=False)

    # 3. Timestamp standardization (UTC -> IST)
    df["created_at_raw"] = df["created_at"]
    is_utc = df["created_at_raw"].astype(str).str.endswith("Z")
    n_utc_raw = int(is_utc.sum())
    df["is_utc_source"] = is_utc

    ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    ts_ist.loc[is_utc] = (
        pd.to_datetime(df.loc[is_utc, "created_at_raw"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ts_ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at_raw"])
    df["created_at_ist"] = ts_ist

    if df["created_at_ist"].isna().sum() > 0:
        raise ValueError("Failed to parse some timestamps!")

    logger.info(f"Timestamp standardization: {n_utc_raw:,} raw UTC rows (legacy_pos, 'Z' suffix) converted to IST.")
    dq_rows.append({
        "Issue": "Mixed UTC and IST timestamps",
        "Rows Before": n_raw,
        "Rows Affected": n_utc_raw,
        "Fix Applied": "Detected UTC timestamps via 'Z' suffix / legacy_pos source_system and converted to IST (+05:30); preserved created_at_raw",
        "Rows After": n_raw,
    })

    # 4. Duplicate order_id removal
    # Prefer 'app' (native IST) over 'legacy_pos' when deduplicating identical orders
    df["_src_priority"] = np.where(df["source_system"] == "app", 0, 1)
    df = df.sort_values(["order_id", "_src_priority"]).reset_index(drop=True)
    n_before_dedup = len(df)
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    n_dups_removed = int(dup_mask.sum())
    df = df.loc[~dup_mask].drop(columns=["_src_priority"]).reset_index(drop=True)
    n_after_dedup = len(df)
    logger.info(f"Duplicate removal: {n_dups_removed:,} duplicate order_id rows removed ({n_before_dedup:,} -> {n_after_dedup:,}).")
    dq_rows.append({
        "Issue": "Duplicate order_id rows",
        "Rows Before": n_before_dedup,
        "Rows Affected": n_dups_removed,
        "Fix Applied": "Deduplicated on order_id after UTC->IST and city normalization, retaining app record over legacy_pos",
        "Rows After": n_after_dedup,
    })

    # 5. Test orders removal
    n_before_test = len(df)
    test_mask = df["is_test"] == True
    n_test_removed = int(test_mask.sum())
    df = df.loc[~test_mask].reset_index(drop=True)
    n_after_test = len(df)
    logger.info(f"Test orders removal: {n_test_removed:,} unique test orders removed ({n_before_test:,} -> {n_after_test:,}).")
    dq_rows.append({
        "Issue": "Test orders (is_test=True / TEST* customer_id)",
        "Rows Before": n_before_test,
        "Rows Affected": n_test_removed,
        "Fix Applied": "Excluded rows where is_test=True (all also had TEST* customer_ids)",
        "Rows After": n_after_test,
    })

    # 6. Refunds linkage & classification
    is_refund = df["status"] == "REFUNDED"
    n_refunds = int(is_refund.sum())
    df["base_order_id"] = np.where(
        is_refund,
        df["order_id"].astype(str).str.replace("-R$", "", regex=True),
        df["order_id"].astype(str),
    )
    logger.info(f"Refund rows identified: {n_refunds:,} unique refund records linked to base_order_id.")
    dq_rows.append({
        "Issue": "Negative refund rows (status=REFUNDED, -R suffix)",
        "Rows Before": n_after_test,
        "Rows Affected": n_refunds,
        "Fix Applied": "Separated/flagged REFUNDED rows, linked to original order via base_order_id, excluded from delivered order counts",
        "Rows After": n_after_test,
    })

    # 7. Missing values & general validation
    # promo_code: NaN means no promo code used -> keep as NULL/empty or 'NONE' in SQL, leave NaN in CSV or explicit 'NONE'? Keeping NaN in CSV is standard, or document it.
    # delivered_minutes: NaN only for CANCELLED and REFUNDED (0 nulls for DELIVERED).
    delivered_mask = df["status"] == "DELIVERED"
    assert df.loc[delivered_mask, "delivered_minutes"].isna().sum() == 0, "Unexpected null delivered_minutes in DELIVERED orders!"
    assert (df.loc[delivered_mask, "gmv"] > 0).all(), "Unexpected non-positive GMV in DELIVERED orders!"
    assert df["customer_id"].isin(customers_raw["customer_id"]).all(), "Unmatched customer_id after test removal!"
    assert df["store_id"].isin(stores_raw["store_id"]).all(), "Unmatched store_id!"

    # 8. Derive business flags (only AFTER IST normalization!)
    df["order_date_ist"] = df["created_at_ist"].dt.date
    df["order_hour_ist"] = df["created_at_ist"].dt.hour
    df["is_night"] = (df["order_hour_ist"] >= 0) & (df["order_hour_ist"] < 4)
    df["is_since_launch"] = df["created_at_ist"] >= LAUNCH_TS_IST
    df["is_on_time"] = pd.Series(pd.NA, index=df.index, dtype="boolean")
    df.loc[delivered_mask, "is_on_time"] = (
        df.loc[delivered_mask, "delivered_minutes"] <= df.loc[delivered_mask, "promised_minutes"]
    ).astype("boolean")
    # Week number relative to 2026-08-03 00:00 IST (Week 1 = Aug 3-9, Week 9 = Sep 28 - Oct 4)
    start_date = pd.Timestamp("2026-08-03 00:00:00")
    df["week_num"] = ((df["created_at_ist"] - start_date).dt.days // 7) + 1

    # Save cleaned_orders.csv
    df.to_csv(PROCESSED_DIR / "cleaned_orders.csv", index=False)
    logger.info(f"Saved cleaned_orders.csv: {len(df):,} rows (DELIVERED={delivered_mask.sum():,}, REFUNDED={n_refunds:,}, CANCELLED={(df['status']=='CANCELLED').sum():,})")

    # Save dimension tables
    customers_clean = customers_raw.copy()
    customers_clean["city"] = standardize_city(customers_clean["city"])
    customers_clean.to_csv(PROCESSED_DIR / "cleaned_customers.csv", index=False)

    stores_clean = stores_raw.copy()
    stores_clean["city"] = standardize_city(stores_clean["city"])
    stores_clean.to_csv(PROCESSED_DIR / "cleaned_stores.csv", index=False)

    riders_clean = riders_raw.copy()
    riders_clean["city"] = standardize_city(riders_clean["city"])
    riders_clean.to_csv(PROCESSED_DIR / "cleaned_riders.csv", index=False)

    exp_raw.to_csv(PROCESSED_DIR / "cleaned_experiment_assignment.csv", index=False)

    # Save cleaned_costs.csv combining hourly rider cost + cost_sheet constants
    costs_clean = rider_cost_raw.copy()
    costs_clean["is_night_hour"] = (costs_clean["hour"] >= 0) & (costs_clean["hour"] < 4)
    costs_clean["gross_margin_on_goods"] = cost_sheet["gross_margin_on_goods"]
    costs_clean["packaging_cost_per_order"] = cost_sheet["packaging_cost_per_order"]
    costs_clean["night_store_cost_per_store_per_night_inr"] = cost_sheet["night_store_cost_per_store_per_night_inr"]
    costs_clean.to_csv(PROCESSED_DIR / "cleaned_costs.csv", index=False)

    # Save data_quality_report.csv
    dq_df = pd.DataFrame(dq_rows)
    dq_df.to_csv(PROCESSED_DIR / "data_quality_report.csv", index=False)
    dq_df.to_csv(REPORT_DIR / "data_quality_report.csv", index=False)
    logger.info("Data quality report saved.")
    print("\nDATA QUALITY SUMMARY:")
    print(dq_df.to_string(index=False))


if __name__ == "__main__":
    clean_data()
