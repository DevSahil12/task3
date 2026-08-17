# Data Lineage & Source-of-Truth Doc

**Project:** Small e-commerce analytics pipeline (sample project for Task 3 — The Data Lifecycle)
**Diagram:** [`../diagram/lineage_diagram.png`](../diagram/lineage_diagram.png) (also see `.svg` / `.gv`)
**Live demo:** [`../dashboard_output/dashboard.html`](../dashboard_output/dashboard.html)

---

## 1. Data sources (where data is born) and update cadence

| # | Source | System / owner | Update frequency | File (raw) |
|---|--------|-----------------|-------------------|------------|
| 1 | Orders | Orders DB (transactional) — owned by **Sales / Engineering** | Real-time (per transaction) | `data/raw/orders_raw.csv` |
| 2 | Customers | CRM system — owned by **CRM Team** | Daily batch sync | `data/raw/customers_raw.csv` |
| 3 | Web/clickstream events | Web analytics — owned by **Marketing / Web Analytics** | Hourly stream | `data/raw/web_events_raw.csv` |
| 4 | Product catalog | PIM / Inventory system — owned by **Inventory Team** | Weekly | `data/raw/product_catalog_raw.csv` |

There are **four independent sources**, not one — this is deliberate. See Pitfalls section below.

---

## 2. Source of truth for each key metric

| Metric | Source of truth (final) | Primary raw source(s) | Computed in | Owner |
|---|---|---|---|---|
| **Daily Revenue (USD)** | `data/processed/final_report.csv` → `daily_revenue_usd` | `orders_raw.csv` | `scripts/02_etl_pipeline.py` → `clean_orders()` + `build_final_report()` | Analytics (pipeline), Sales/Eng (raw data) |
| **Daily Order Count** | `final_report.csv` → `daily_order_count` | `orders_raw.csv` | `build_final_report()` | Analytics |
| **Web Conversion Rate** | `final_report.csv` → `conversion_rate` | `web_events_raw.csv` | `clean_web_events()` + `build_final_report()` | Marketing / Web Analytics |
| **Active Customers (total)** | `final_report.csv` → `active_customers_total` | `customers_raw.csv` | `clean_customers()` + `build_final_report()` | CRM Team |
| **Avg Customer LTV (USD)** | `final_report.csv` → `avg_customer_ltv_usd` | `orders_raw.csv` + `customers_raw.csv` | `build_final_report()` | Analytics |

**Rule of thumb:** if two numbers ever disagree, `data/processed/final_report.csv` wins — it is the only
artifact downstream dashboards/stakeholders should read from. Nobody should compute revenue by
re-reading `orders_raw.csv` directly; that raw file is allowed to contain currency bugs and duplicate
rows that only the pipeline is responsible for fixing (see below).

---

## 3. Transformations and stage ownership (Step 4)

| Stage | What happens | Owner |
|---|---|---|
| `VALIDATE` | Check nulls, duplicate `order_id`s, referential integrity (orders reference real products) | Data Engineering |
| `CLEAN_ORDERS` | Drop duplicate `order_id`s, normalize INR amounts back to USD (regional checkout bug), parse timestamps | Data Engineering |
| `CLEAN_CUSTOMERS` | Fill missing `region` as `"Unknown"`, cast `is_active` to boolean | CRM Team / Data Engineering |
| `CLEAN_WEB_EVENTS` | Drop anonymous sessions (`customer_id` is null) before customer-level joins | Marketing / Web Analytics |
| `AGGREGATE` | Join orders + customers + product catalog, compute daily KPI report | Analytics |
| `DASHBOARD` | Render `dashboard.png` / `dashboard.html` from `final_report.csv` | Analytics |

Full transformation code lives in `scripts/02_etl_pipeline.py` — each function is docstringed with its
owner so this table and the code cannot drift apart silently.

---

## 4. Retention & privacy (Step 5)

| Data | Retention | Privacy / access note |
|---|---|---|
| Raw sources (`data/raw/*.csv`) | 90 days, then deleted | Contains `customer_id`; access restricted to Data Engineering |
| Processed/staged tables (`data/processed/*.csv`, excluding `final_report.csv`) | 1 year | `customer_id` / `region` masked after 180 days |
| `final_report.csv` (aggregated, no PII) | Retained indefinitely (aggregate KPIs only, no customer-level rows) | Open to all internal stakeholders |
| Web events (`web_events_raw.csv`) | 90 days | Anonymous sessions (`customer_id` = null) are excluded from any customer-level export |

No customer PII (name, email, address) is collected anywhere in this project — the raw customer table
only carries `customer_id`, `region`, `signup_date`, and `is_active`. `customer_id` itself is still
treated as an identifier and is subject to the masking rule above.

---

## 5. Validation: tracing one real metric end-to-end (Step 6)

`scripts/03_validate_lineage.py` independently re-derives **`daily_revenue_usd` for 2026-08-03**
directly from `data/raw/orders_raw.csv` (duplicate removal + INR→USD normalization applied by hand,
mirroring — but not calling — the ETL code) and compares it to what `final_report.csv` reports for
that date.

Result of the last run (also saved to `data/processed/lineage_trace_result.csv`):

```
[FINAL REPORT]  final_report.csv -> daily_revenue_usd = 4084.72
[RAW SOURCE]    orders_raw.csv -> 11 raw order rows on 2026-08-03
  - normalized 3 INR row(s) back to USD
[RE-DERIVED]    manually recomputed from raw -> daily_revenue_usd = 4084.72
PASS: final report matches raw source trace for 2026-08-03 (4084.72 == 4084.72)
```

This is the live proof that the diagram above matches what the code actually does.

---

## 6. Pitfalls checklist (explicitly addressed)

- **"Assuming one tidy source when there are several."** → 4 separate sources are modeled
  (Orders DB, CRM, Web Analytics, PIM), each with its own cadence and owner; none of them alone is
  the source of truth for any metric — only the joined, aggregated `final_report.csv` is.
- **"No clear owner per stage."** → every stage in Section 3 has a named owner, and the ETL code
  logs the owner at runtime (`pipeline_run_log.csv`).
- **"Ignoring deletion/retention until it becomes a compliance problem."** → Section 4 defines
  retention windows and PII handling up front, before any real compliance review.
