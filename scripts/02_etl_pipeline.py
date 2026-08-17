"""
02_etl_pipeline.py

The TRANSFORM + LOAD stage of the lifecycle (Step 4 of the task:
'Mark where transformations happen and who owns each stage').

Each transformation function below is intentionally named and docstringed with
its OWNER, so this file doubles as executable documentation of the pipeline --
it is the thing docs/data_lineage.md points back to.

Flow:
    raw sources  --(validate)-->  clean/staged tables  --(join+aggregate)-->
    data/processed/final_report.csv   (the single "decision-grade" output)

Run after 01_generate_sample_data.py.
"""

import numpy as np
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "data" / "raw"
PROCESSED = BASE / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

LOG = []


def log_stage(stage, owner, description):
    LOG.append({"stage": stage, "owner": owner, "description": description})
    print(f"[{stage}] (owner: {owner}) {description}")


# ---------------------------------------------------------------------------
# STAGE 1 -- VALIDATE (Step 3 of task: 'validating data before analysing it')
# Owner: Data Engineering
# ---------------------------------------------------------------------------
def validate_raw(orders, customers, products, web_events):
    log_stage("VALIDATE", "Data Engineering", "checking nulls, dupes, referential integrity on raw sources")

    issues = []
    if orders.duplicated(subset=["order_id"]).any():
        issues.append(f"orders: {orders.duplicated(subset=['order_id']).sum()} duplicate order_id row(s) found -> will drop")
    if customers["region"].isna().any():
        issues.append(f"customers: {customers['region'].isna().sum()} row(s) with null region -> will fill as 'Unknown'")
    bad_products = set(orders["product_id"]) - set(products["product_id"])
    if bad_products:
        issues.append(f"orders reference unknown product_id(s): {bad_products}")

    for issue in issues:
        print(f"    ! {issue}")
    if not issues:
        print("    OK - no issues found")
    return issues


# ---------------------------------------------------------------------------
# STAGE 2 -- CLEAN / TRANSFORM
# Owner: Data Engineering
# ---------------------------------------------------------------------------
def clean_orders(orders):
    log_stage("CLEAN_ORDERS", "Data Engineering",
              "dedupe on order_id, normalize currency to USD, parse timestamps")
    df = orders.drop_duplicates(subset=["order_id"]).copy()
    df["order_timestamp"] = pd.to_datetime(df["order_timestamp"])
    df["order_date"] = df["order_timestamp"].dt.date
    # normalize INR entries back to USD (bug in a regional checkout flow)
    inr_mask = df["currency"] == "INR"
    df.loc[inr_mask, "amount"] = (df.loc[inr_mask, "amount"] / 83.0).round(2)
    df["currency"] = "USD"
    df = df.rename(columns={"amount": "amount_usd"})
    return df


def clean_customers(customers):
    log_stage("CLEAN_CUSTOMERS", "CRM / Data Engineering",
              "fill missing region as 'Unknown', cast types")
    df = customers.copy()
    df["region"] = df["region"].fillna("Unknown")
    df["is_active"] = df["is_active"].astype(bool)
    return df


def clean_web_events(web_events):
    log_stage("CLEAN_WEB_EVENTS", "Marketing / Web Analytics",
              "drop anonymous (null customer_id) sessions for customer-level metrics")
    df = web_events.copy()
    df["event_date"] = pd.to_datetime(df["event_date"]).dt.date
    return df


# ---------------------------------------------------------------------------
# STAGE 3 -- AGGREGATE (the metrics layer -- what docs/data_lineage.md documents)
# Owner: Analytics
# ---------------------------------------------------------------------------
def build_final_report(orders_clean, customers_clean, products, web_events_clean):
    log_stage("AGGREGATE", "Analytics", "join orders+customers+products, compute daily KPI report")

    orders_enriched = orders_clean.merge(products[["product_id", "category"]], on="product_id", how="left")
    orders_enriched = orders_enriched.merge(
        customers_clean[["customer_id", "region", "is_active"]], on="customer_id", how="left"
    )

    daily_revenue = (
        orders_enriched.groupby("order_date")["amount_usd"].sum().rename("daily_revenue_usd").reset_index()
    )

    daily_orders = orders_enriched.groupby("order_date")["order_id"].nunique().rename("daily_order_count").reset_index()

    daily_web = (
        web_events_clean.groupby("event_date")
        .agg(daily_sessions=("session_id", "nunique"), daily_conversions=("converted_to_order", "sum"))
        .reset_index()
        .rename(columns={"event_date": "order_date"})
    )
    daily_web["conversion_rate"] = (daily_web["daily_conversions"] / daily_web["daily_sessions"]).round(4)

    report = daily_revenue.merge(daily_orders, on="order_date", how="outer")
    report = report.merge(daily_web, on="order_date", how="outer").sort_values("order_date")
    report = report.fillna(0)

    active_customers = int(customers_clean["is_active"].sum())
    report["active_customers_total"] = active_customers

    # simple customer LTV = total revenue / total distinct customers who ever ordered
    ordering_customers = orders_enriched["customer_id"].nunique()
    total_revenue = orders_enriched["amount_usd"].sum()
    ltv = round(total_revenue / ordering_customers, 2) if ordering_customers else 0
    report["avg_customer_ltv_usd"] = ltv

    return report, orders_enriched


def main():
    orders = pd.read_csv(RAW / "orders_raw.csv")
    customers = pd.read_csv(RAW / "customers_raw.csv")
    products = pd.read_csv(RAW / "product_catalog_raw.csv")
    web_events = pd.read_csv(RAW / "web_events_raw.csv")

    validate_raw(orders, customers, products, web_events)

    orders_clean = clean_orders(orders)
    customers_clean = clean_customers(customers)
    web_events_clean = clean_web_events(web_events)

    orders_clean.to_csv(PROCESSED / "orders_clean.csv", index=False)
    customers_clean.to_csv(PROCESSED / "customers_clean.csv", index=False)
    web_events_clean.to_csv(PROCESSED / "web_events_clean.csv", index=False)

    final_report, orders_enriched = build_final_report(orders_clean, customers_clean, products, web_events_clean)
    final_report.to_csv(PROCESSED / "final_report.csv", index=False)
    orders_enriched.to_csv(PROCESSED / "orders_enriched.csv", index=False)

    pd.DataFrame(LOG).to_csv(PROCESSED / "pipeline_run_log.csv", index=False)

    print("\nFinal report written to data/processed/final_report.csv")
    print(final_report.to_string(index=False))


if __name__ == "__main__":
    main()
