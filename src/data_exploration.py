"""Phase 1: Comprehensive Exploratory Data Analysis for Zippto Night Owl."""

import json
import os
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw")
REPORT_DIR = Path("data/reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def run_eda():
    print("=" * 80)
    print("PHASE 1: EXPLORATORY DATA ANALYSIS - ZIPTO NIGHT OWL")
    print("=" * 80)

    # Load all files
    orders = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DIR / "riders.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    tables = {
        "orders": orders,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment_assignment": exp,
        "cost_rider_by_hour": rider_cost,
    }

    print("\n1. TABLE SHAPES & COLUMNS:")
    overview_rows = []
    for name, df in tables.items():
        print(f"  - {name}: {df.shape[0]:,} rows x {df.shape[1]} cols | cols: {list(df.columns)}")
        overview_rows.append({
            "table": name,
            "rows": len(df),
            "columns": df.shape[1],
            "column_names": ", ".join(df.columns),
        })
    pd.DataFrame(overview_rows).to_csv(REPORT_DIR / "dataset_overview.csv", index=False)

    print("\n2. COST SHEET JSON:")
    print(json.dumps(cost_sheet, indent=2))

    print("\n3. MISSING VALUES:")
    missing_rows = []
    for name, df in tables.items():
        na = df.isna().sum()
        for col, cnt in na.items():
            if cnt > 0:
                pct = cnt / len(df) * 100
                print(f"  - {name}.{col}: {cnt:,} ({pct:.2f}%)")
                missing_rows.append({"table": name, "column": col, "missing_count": int(cnt), "missing_pct": round(pct, 4)})
    pd.DataFrame(missing_rows).to_csv(REPORT_DIR / "missing_values_summary.csv", index=False)

    print("\n4. ORDERS DATA TYPES & SAMPLE:")
    print(orders.dtypes)

    print("\n5. STATUS & IS_TEST BREAKDOWN:")
    print("Status counts:\n", orders["status"].value_counts(dropna=False))
    print("\nis_test counts:\n", orders["is_test"].value_counts(dropna=False))
    print("\nCross-tab status vs is_test:\n", pd.crosstab(orders["status"], orders["is_test"], dropna=False))

    print("\n6. DUPLICATE CHECK IN ORDERS:")
    exact_dups = orders.duplicated().sum()
    id_dups = orders["order_id"].duplicated().sum()
    id_dups_all = orders[orders["order_id"].duplicated(keep=False)]
    print(f"  - Exact full-row duplicates: {exact_dups:,}")
    print(f"  - Duplicate order_id rows (keep='first'): {id_dups:,}")
    print(f"  - Total rows involved in duplicate order_ids: {len(id_dups_all):,}")
    if len(id_dups_all) > 0:
        # Check if duplicate order_ids are identical or differ in some columns
        non_exact_id_dups = len(id_dups_all) - exact_dups * 2
        print(f"  - Sample duplicate order_ids:")
        sample_ids = id_dups_all["order_id"].unique()[:3]
        print(id_dups_all[id_dups_all["order_id"].isin(sample_ids)].sort_values("order_id").to_string())

    print("\n7. CITY SPELLINGS ACROSS TABLES:")
    print("  - orders.city:\n", orders["city"].value_counts(dropna=False))
    print("  - customers.city:\n", customers["city"].value_counts(dropna=False))
    print("  - stores.city:\n", stores["city"].value_counts(dropna=False))
    print("  - riders.city:\n", riders["city"].value_counts(dropna=False))

    print("\n8. TIMESTAMPS & SOURCE_SYSTEM:")
    print("source_system counts:\n", orders["source_system"].value_counts(dropna=False))
    has_z = orders["created_at"].astype(str).str.endswith("Z")
    has_t = orders["created_at"].astype(str).str.contains("T")
    print("\nCross-tab source_system vs ends_with_Z:\n", pd.crosstab(orders["source_system"], has_z, rownames=["source_system"], colnames=["ends_with_Z"]))
    print("\nSample created_at by source_system:")
    for src in orders["source_system"].dropna().unique():
        samples = orders.loc[orders["source_system"] == src, "created_at"].head(5).tolist()
        print(f"  - {src}: {samples}")

    print("\n9. REFUNDS ANALYSIS:")
    refunds = orders[orders["status"] == "REFUNDED"]
    neg_gmv = orders[orders["gmv"] < 0]
    print(f"  - status == 'REFUNDED' count: {len(refunds):,}")
    print(f"  - gmv < 0 count: {len(neg_gmv):,}")
    print(f"  - Refunds with '-R' suffix in order_id: {refunds['order_id'].astype(str).str.endswith('-R').sum():,}")
    print(f"  - Refunds GMV min/max/sum: {refunds['gmv'].min()}, {refunds['gmv'].max()}, {refunds['gmv'].sum():.2f}")
    print("  - Sample refunds:\n", refunds.head(5)[["order_id", "customer_id", "status", "gmv", "discount", "delivery_fee", "created_at", "is_test"]].to_string())

    # Check if base order_id exists in orders
    refund_base_ids = refunds["order_id"].astype(str).str.replace("-R$", "", regex=True)
    matched_base = refund_base_ids.isin(orders["order_id"]).sum()
    print(f"  - Refund base order_ids found in orders: {matched_base:,} / {len(refunds):,}")

    print("\n10. NUMERIC RANGES & PROMO CODES:")
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        s = orders[col]
        print(f"  - {col}: min={s.min()}, p50={s.median()}, max={s.max()}, nulls={s.isna().sum():,}")
    print("  - promo_code counts:\n", orders["promo_code"].value_counts(dropna=False))

    print("\n11. REFERENTIAL INTEGRITY:")
    print(f"  - orders.customer_id not in customers: {(~orders['customer_id'].isin(customers['customer_id'])).sum():,}")
    print(f"  - orders.store_id not in stores: {(~orders['store_id'].isin(stores['store_id'])).sum():,}")
    print(f"  - orders.rider_id not in riders (non-null): {(~orders['rider_id'].dropna().isin(riders['rider_id'])).sum():,}")
    print(f"  - customers not in experiment_assignment: {(~customers['customer_id'].isin(exp['customer_id'])).sum():,}")
    print(f"  - experiment_assignment groups:\n{exp['experiment_group'].value_counts(dropna=False)}")

    print("\n12. TEST ORDERS CHECK:")
    test_orders = orders[orders["is_test"] == True]
    print(f"  - is_test == True: {len(test_orders):,}")
    print("  - status of is_test==True:\n", test_orders["status"].value_counts(dropna=False))
    # Check any other test patterns
    print(f"  - order_id starting with TEST: {orders['order_id'].astype(str).str.contains('TEST', case=False).sum()}")
    print(f"  - customer_id starting with TEST: {orders['customer_id'].astype(str).str.contains('TEST', case=False).sum()}")


if __name__ == "__main__":
    run_eda()
