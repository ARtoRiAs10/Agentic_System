"""
Mock data warehouse + pipeline metadata source. Swap for real integrations:
  - get_table_stats -> a scheduled query against Snowflake/BigQuery/Redshift
    (or a tool like Great Expectations / Monte Carlo output)
  - get_pipeline_logs -> Airflow/dbt run logs
  - get_recent_code_changes -> GitHub API on the pipeline repo
  - apply_fix -> real backfill jobs / alerting system calls
"""

MONITORED_TABLES = ["orders_fact", "users_dim"]

_BASELINES = {
    "orders_fact": {"columns": {
        "order_id": {"dtype": "string", "null_rate": 0.0},
        "customer_id": {"dtype": "string", "null_rate": 0.0},
        "amount_usd": {"dtype": "float", "null_rate": 0.01, "mean": 84.5},
        "discount_code": {"dtype": "string", "null_rate": 0.6},
    }},
    "users_dim": {"columns": {
        "user_id": {"dtype": "string", "null_rate": 0.0},
        "signup_country": {"dtype": "string", "null_rate": 0.02},
        "lifetime_value_usd": {"dtype": "float", "null_rate": 0.05, "mean": 210.0},
    }},
}

# "current" stats simulate a couple of injected anomalies for the demo:
# orders_fact.amount_usd null rate spiked, and its mean shifted; users_dim.signup_country got a dtype change
_CURRENT = {
    "orders_fact": {"columns": {
        "order_id": {"dtype": "string", "null_rate": 0.0},
        "customer_id": {"dtype": "string", "null_rate": 0.0},
        "amount_usd": {"dtype": "float", "null_rate": 0.22, "mean": 142.0},
        "discount_code": {"dtype": "string", "null_rate": 0.6},
    }},
    "users_dim": {"columns": {
        "user_id": {"dtype": "string", "null_rate": 0.0},
        "signup_country": {"dtype": "integer", "null_rate": 0.02},
        "lifetime_value_usd": {"dtype": "float", "null_rate": 0.05, "mean": 225.0},
    }},
}

_PIPELINE_LOGS = {
    "orders_fact": "Run 2026-07-16 03:00 UTC: SUCCESS, 1.2M rows loaded. "
                   "WARNING: upstream `payments_raw` schema change detected, amount field "
                   "now includes tax as of the new payments-service release.",
    "users_dim": "Run 2026-07-16 03:00 UTC: SUCCESS, 40k rows loaded. "
                 "NOTE: `signup_country` now sourced from a new geo-IP enrichment step.",
}

_CODE_CHANGES = {
    "orders_fact": "Commit a1b2c3d (2026-07-15) 'Update amount_usd to include tax per new payments API' "
                   "by data-eng-bot — modified transforms/orders_fact.sql",
    "users_dim": "Commit f9e8d7c (2026-07-14) 'Switch signup_country to geo-IP numeric country codes' "
                 "by jsmith — modified transforms/users_dim.sql",
}


def get_table_stats(table):
    return {"table": table, "columns": _CURRENT.get(table, {}).get("columns", {})}


def get_baseline_stats(table):
    return {"table": table, "columns": _BASELINES.get(table, {}).get("columns", {})}


def get_pipeline_logs(table):
    return _PIPELINE_LOGS.get(table, f"No logs found for {table}")


def get_recent_code_changes(table):
    return _CODE_CHANGES.get(table, f"No recent commits found for {table}")


def apply_fix(table, fix_type, anomaly):
    print(f"    [mock apply] Applied '{fix_type}' fix to {table}.{anomaly['column']}")
    return True
