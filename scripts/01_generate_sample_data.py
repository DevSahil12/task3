"""
01_generate_sample_data.py

Simulates the RAW DATA SOURCES for the project (Step 1 of the task: 'List every
data source the project uses and how often it updates').

This project is a small e-commerce analytics pipeline. There are 4 independent
sources of truth, each owned by a different system/team, each updating on a
different cadence -- this is intentional: the biggest pitfall this task warns
about is "assuming one tidy source when there are several."

Sources created:
  1. orders_raw.csv        -- Orders DB (transactional)      -> updates REAL-TIME
  2. customers_raw.csv      -- CRM system                     -> updates DAILY (batch)
  3. web_events_raw.csv     -- Web/clickstream analytics       -> updates HOURLY (stream)
  4. product_catalog_raw.csv -- Inventory/PIM system           -> updates WEEKLY

Data is intentionally a bit messy (dupes, a null, mixed currency) so that the
ETL step has real validation/cleaning work to demonstrate.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

RNG = np.random.default_rng(42)
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = datetime(2026, 8, 1)
N_DAYS = 14
N_CUSTOMERS = 40
N_PRODUCTS = 12

# ---------------------------------------------------------------------------
# 1. product_catalog_raw.csv  (source: Inventory/PIM system, updates WEEKLY)
# ---------------------------------------------------------------------------
product_ids = [f"P{i:03d}" for i in range(1, N_PRODUCTS + 1)]
categories = ["Electronics", "Home", "Apparel", "Grocery"]
products = pd.DataFrame({
    "product_id": product_ids,
    "product_name": [f"Product {i}" for i in range(1, N_PRODUCTS + 1)],
    "category": RNG.choice(categories, N_PRODUCTS),
    "unit_price_usd": np.round(RNG.uniform(5, 250, N_PRODUCTS), 2),
    "catalog_last_updated": [(START_DATE - timedelta(days=int(RNG.integers(0, 7)))).date() for _ in range(N_PRODUCTS)],
})
products.to_csv(RAW_DIR / "product_catalog_raw.csv", index=False)

# ---------------------------------------------------------------------------
# 2. customers_raw.csv  (source: CRM system, updates DAILY)
# ---------------------------------------------------------------------------
customer_ids = [f"C{i:03d}" for i in range(1, N_CUSTOMERS + 1)]
signup_dates = [START_DATE - timedelta(days=int(RNG.integers(0, 400))) for _ in range(N_CUSTOMERS)]
customers = pd.DataFrame({
    "customer_id": customer_ids,
    "signup_date": [d.date() for d in signup_dates],
    "region": RNG.choice(["North", "South", "East", "West"], N_CUSTOMERS),
    "is_active": RNG.choice([True, True, True, False], N_CUSTOMERS),  # ~75% active
    "crm_last_synced": [START_DATE.date()] * N_CUSTOMERS,
})
# inject one null to simulate real-world messiness the ETL must catch
customers.loc[5, "region"] = None
customers.to_csv(RAW_DIR / "customers_raw.csv", index=False)

# ---------------------------------------------------------------------------
# 3. orders_raw.csv  (source: Orders DB, updates REAL-TIME / transactional)
# ---------------------------------------------------------------------------
rows = []
order_seq = 1
for day_offset in range(N_DAYS):
    order_date = START_DATE + timedelta(days=day_offset)
    n_orders = int(RNG.integers(8, 20))
    for _ in range(n_orders):
        cust = RNG.choice(customer_ids)
        prod = RNG.choice(product_ids)
        qty = int(RNG.integers(1, 5))
        # simulate mixed currency entries from a regional checkout bug (INR vs USD)
        currency = RNG.choice(["USD", "USD", "USD", "INR"])
        price = float(products.loc[products.product_id == prod, "unit_price_usd"].iloc[0])
        amount = round(price * qty, 2)
        if currency == "INR":
            amount = round(amount * 83.0, 2)  # stored in INR, needs normalizing back to USD in ETL
        rows.append({
            "order_id": f"O{order_seq:05d}",
            "order_timestamp": order_date + timedelta(hours=int(RNG.integers(0, 23)), minutes=int(RNG.integers(0, 59))),
            "customer_id": cust,
            "product_id": prod,
            "quantity": qty,
            "amount": amount,
            "currency": currency,
        })
        order_seq += 1

orders = pd.DataFrame(rows)
# inject a duplicate row to simulate a real transactional-log replay issue
dup = orders.iloc[[3]].copy()
orders = pd.concat([orders, dup], ignore_index=True)
orders.to_csv(RAW_DIR / "orders_raw.csv", index=False)

# ---------------------------------------------------------------------------
# 4. web_events_raw.csv  (source: Clickstream/web analytics, updates HOURLY)
# ---------------------------------------------------------------------------
event_rows = []
event_seq = 1
for day_offset in range(N_DAYS):
    event_date = START_DATE + timedelta(days=day_offset)
    n_sessions = int(RNG.integers(30, 60))
    for _ in range(n_sessions):
        cust = RNG.choice(customer_ids + [None])  # anonymous sessions have no customer_id
        converted = bool(RNG.choice([True, False], p=[0.28, 0.72]))
        event_rows.append({
            "session_id": f"S{event_seq:06d}",
            "event_date": event_date.date(),
            "customer_id": cust,
            "page_views": int(RNG.integers(1, 12)),
            "converted_to_order": converted,
        })
        event_seq += 1

web_events = pd.DataFrame(event_rows)
web_events.to_csv(RAW_DIR / "web_events_raw.csv", index=False)

print("Raw sources generated in data/raw/:")
for f in sorted(RAW_DIR.glob("*.csv")):
    df = pd.read_csv(f)
    print(f"  - {f.name:28s} rows={len(df):4d}  cols={list(df.columns)}")
