"""
03_validate_lineage.py

Step 6 of the task: "Validate the diagram by tracing one real metric end-to-end."

This script picks ONE real day and ONE real metric (daily_revenue_usd for
2026-08-03), and manually re-derives it directly from the RAW source file
(bypassing the pipeline entirely), then asserts it matches what
data/processed/final_report.csv produced.

This is the live, demoable proof that the lineage diagram and the pipeline
code actually agree with each other -- not just a diagram that "looks right".

Run after 02_etl_pipeline.py. Exits non-zero if the trace does not match,
so it can be used as a CI/grading check.
"""

import sys
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "data" / "raw"
PROCESSED = BASE / "data" / "processed"

TRACE_DATE = "2026-08-03"
METRIC = "daily_revenue_usd"

print(f"Tracing metric '{METRIC}' for {TRACE_DATE} end-to-end")
print("=" * 70)

# --- Step A: value reported by the final, decision-grade report -----------
final_report = pd.read_csv(PROCESSED / "final_report.csv")
reported_value = final_report.loc[final_report["order_date"] == TRACE_DATE, METRIC].iloc[0]
print(f"[FINAL REPORT]      data/processed/final_report.csv -> {METRIC} = {reported_value:.2f}")

# --- Step B: re-derive independently, straight from the RAW source --------
orders_raw = pd.read_csv(RAW / "orders_raw.csv")
products_raw = pd.read_csv(RAW / "product_catalog_raw.csv")

orders_raw["order_timestamp"] = pd.to_datetime(orders_raw["order_timestamp"])
orders_raw["order_date"] = orders_raw["order_timestamp"].dt.date.astype(str)

day_orders = orders_raw[orders_raw["order_date"] == TRACE_DATE].copy()
print(f"[RAW SOURCE]         data/raw/orders_raw.csv -> {len(day_orders)} raw order rows on {TRACE_DATE}")

# reproduce the SAME transformations the ETL applies, independently:
before_dedupe = len(day_orders)
day_orders = day_orders.drop_duplicates(subset=["order_id"])
if before_dedupe != len(day_orders):
    print(f"  - removed {before_dedupe - len(day_orders)} duplicate order_id row(s) (matches ETL CLEAN_ORDERS stage)")

inr_mask = day_orders["currency"] == "INR"
n_inr = inr_mask.sum()
day_orders.loc[inr_mask, "amount"] = (day_orders.loc[inr_mask, "amount"] / 83.0).round(2)
if n_inr:
    print(f"  - normalized {n_inr} INR row(s) back to USD (matches ETL currency-normalization step)")

recomputed_value = round(day_orders["amount"].sum(), 2)
print(f"[RE-DERIVED]         manually recomputed from raw -> {METRIC} = {recomputed_value:.2f}")

# --- Step C: assert they match ---------------------------------------------
print("=" * 70)
match = abs(reported_value - recomputed_value) < 0.01
if match:
    print(f"PASS: final report matches raw source trace for {TRACE_DATE} "
          f"({reported_value:.2f} == {recomputed_value:.2f})")
else:
    print(f"FAIL: mismatch! report={reported_value:.2f} vs recomputed={recomputed_value:.2f}")

# also write the trace result to disk so it can be shown in the dashboard
trace_result = pd.DataFrame([{
    "metric": METRIC,
    "trace_date": TRACE_DATE,
    "value_in_final_report": reported_value,
    "value_recomputed_from_raw": recomputed_value,
    "raw_row_count": before_dedupe,
    "duplicates_removed": before_dedupe - len(day_orders) if before_dedupe != len(day_orders) else 0,
    "currency_rows_normalized": int(n_inr),
    "status": "PASS" if match else "FAIL",
}])
trace_result.to_csv(PROCESSED / "lineage_trace_result.csv", index=False)
print(f"\nTrace result saved to data/processed/lineage_trace_result.csv")

sys.exit(0 if match else 1)
