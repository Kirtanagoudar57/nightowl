"""Phase 4: Execute all 12 Business Questions in PostgreSQL and export answer table."""

import re
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text
from src.database import get_sqlalchemy_url

SQL_PATH = Path("sql/business_questions.sql")
OUT_DIR = Path("outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def parse_queries(sql_text: str) -> dict[str, str]:
    pattern = re.compile(r"-- \[(Q\d+)\]\s*\n(.*?)(?=\n-- Q\d+:|\Z)", re.DOTALL)
    queries = {}
    for m in pattern.finditer(sql_text):
        qid = m.group(1)
        sql = m.group(2).strip().rstrip(";")
        queries[qid] = sql
    return queries


def main():
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    queries = parse_queries(sql_text)
    engine = create_engine(get_sqlalchemy_url())

    results = {}
    with engine.connect() as conn:
        for qid, sql in queries.items():
            df = pd.read_sql(text(sql), conn)
            results[qid] = df
            print(f"\n=== {qid} ===")
            print(df.to_string(index=False))

    # Build structured summary table for all 12 questions
    q1_val = f"{int(results['Q1'].iloc[0]['delivered_orders']):,}"
    q2_str = "; ".join(
        f"#{int(r['city_rank'])} {r['city']}: ₹{r['net_gmv']:,.2f}"
        for _, r in results["Q2"].iterrows()
    )
    q3_row = results["Q3"].iloc[0]
    q3_str = f"{q3_row['night_order_share_pct']:.2f}% ({int(q3_row['night_orders']):,} / {int(q3_row['total_delivered_since_launch']):,})"
    q4_str = "; ".join(f"{r['time_band']}: ₹{r['avg_order_value_gmv']:,.2f}" for _, r in results["Q4"].iterrows())
    q5_str = "; ".join(f"{r['time_band']}: {r['on_time_pct']:.2f}%" for _, r in results["Q5"].iterrows())
    q6_str = "; ".join(f"{r['time_band']}: ₹{r['contribution_per_order']:,.2f}" for _, r in results["Q6"].iterrows())
    q7_row = results["Q7"].iloc[0]
    q7_str = f"{q7_row['city']} (₹{q7_row['contribution_per_night_order']:,.2f} per night order)"
    q8_row = results["Q8"].iloc[0]
    q8_str = f"{q8_row['night_repeat_rate_pct']:.2f}% ({int(q8_row['repeat_night_customers']):,} / {int(q8_row['night_customers']):,})"
    q9_str = "; ".join(f"{r['time_band']}: {r['refund_rate_pct']:.2f}%" for _, r in results["Q9"].iterrows())
    q10_str = f"{int(results['Q10'].iloc[0]['duplicate_rows_removed']):,}"
    q11_str = f"{int(results['Q11'].iloc[0]['raw_utc_rows']):,}"
    q12_df = results["Q12"]
    fd_rate = q12_df.loc[q12_df["experiment_group"] == "free_delivery", "night_orders_per_assigned_user"].iloc[0]
    ct_rate = q12_df.loc[q12_df["experiment_group"] == "control", "night_orders_per_assigned_user"].iloc[0]
    lift = q12_df["pct_lift_free_delivery_vs_control"].iloc[0]
    q12_str = f"Free Delivery: {fd_rate:.4f} | Control: {ct_rate:.4f} | Lift: +{lift:.2f}%"

    questions_meta = [
        (1, "How many delivered orders are there after cleaning across all 16 weeks?", q1_val,
         "Out of 340,249 raw rows, removing 3,702 duplicates, 900 unique test orders, 10,005 refunds, and 8,661 cancellations leaves 316,981 delivered orders."),
        (2, "Net GMV (GMV minus refunds) by city since launch, ranked highest to lowest.", q2_str,
         "Bengaluru and Mumbai lead net GMV since launch, followed by Gurugram and Hyderabad."),
        (3, "Percentage of orders since launch that are night orders (00:00–04:00 IST).", q3_str,
         "Night orders represent a meaningful but minority share of total post-launch volume."),
        (4, "Average order value (GMV) for night and day orders since launch.", q4_str,
         "Compares basket size between late-night and daytime ordering occasions."),
        (5, "On-time delivery percentage for night and day orders since launch.", q5_str,
         "Measures SLA adherence (delivered_minutes <= promised_minutes) across night vs day."),
        (6, "Contribution margin per order for night and day orders since launch.", q6_str,
         "Night orders incur ₹58/order rider cost plus ₹2,300/store-night fixed cost across all 16 night-enabled stores (896 store-nights), driving negative unit economics."),
        (7, "City with the most negative contribution margin per night order.", q7_str,
         "Low night order volume per store spreads the ₹2,300 store-night fixed cost over too few orders."),
        (8, "Night repeat rate (% of night customers with 2+ night orders since launch).", q8_str,
         "Shows whether night users return for repeat late-night orders."),
        (9, "Refund rate (Refunded GMV / GMV * 100) for night and day orders since launch.", q9_str,
         "Links negative refund rows to original orders via base_order_id to avoid time-of-day misattribution."),
        (10, "How many duplicate order rows were removed?", q10_str,
         "Deduplicated on order_id after UTC->IST and city normalization (retaining app over legacy_pos)."),
        (11, "How many raw rows have timestamps in UTC?", q11_str,
         "All legacy_pos rows carry a 'Z' UTC suffix; converted to IST (+05:30) without double-counting."),
        (12, "Night orders per assigned user (free_delivery vs control) and % lift.", q12_str,
         "Intent-to-treat comparison using all assigned users as denominator."),
    ]

    summary_rows = []
    for qnum, qtext, ans, interp in questions_meta:
        summary_rows.append({
            "question_number": qnum,
            "business_question": qtext,
            "final_answer": ans,
            "business_interpretation": interp,
            "sql_query": queries[f"Q{qnum}"],
        })
    out_df = pd.DataFrame(summary_rows)
    out_df.to_csv(OUT_DIR / "business_questions_answers.csv", index=False)
    print(f"\nSaved {OUT_DIR / 'business_questions_answers.csv'}")


if __name__ == "__main__":
    main()
