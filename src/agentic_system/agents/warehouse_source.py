"""Mock warehouse + pipeline metadata. Swap for Snowflake/BigQuery/Airflow/GitHub."""

from __future__ import annotations

MONITORED_TABLES = ["orders_fact", "users_dim"]
_BASELINES = {
    "orders_fact": {
        "columns": {
            "order_id": {"dtype": "string", "null_rate": 0.0},
            "customer_id": {"dtype": "string", "null_rate": 0.0},
            "amount_usd": {"dtype": "float", "null_rate": 0.01, "mean": 84.5},
            "discount_code": {"dtype": "string", "null_rate": 0.6},
        }
    },
    "users_dim": {
        "columns": {
            "user_id": {"dtype": "string", "null_rate": 0.0},
            "signup_country": {"dtype": "string", "null_rate": 0.02},
            "lifetime_value_usd": {"dtype": "float", "null_rate": 0.05, "mean": 210.0},
        }
    },
}
_CURRENT = {
    "orders_fact": {
        "columns": {
            "order_id": {"dtype": "string", "null_rate": 0.0},
            "customer_id": {"dtype": "string", "null_rate": 0.0},
            "amount_usd": {"dtype": "float", "null_rate": 0.22, "mean": 142.0},
            "discount_code": {"dtype": "string", "null_rate": 0.6},
        }
    },
    "users_dim": {
        "columns": {
            "user_id": {"dtype": "string", "null_rate": 0.0},
            "signup_country": {"dtype": "integer", "null_rate": 0.02},
            "lifetime_value_usd": {"dtype": "float", "null_rate": 0.05, "mean": 225.0},
        }
    },
}
_PIPELINE_LOGS = {
    "orders_fact": (
        "Run 2026-07-16 03:00 UTC: SUCCESS, 1.2M rows loaded. WARNING: upstream "
        "payments_raw schema change; amount now includes tax."
    ),
    "users_dim": "Run 2026-07-16 03:00 UTC: SUCCESS, 40k rows. NOTE: signup_country from new geo-IP step.",
}
_CODE_CHANGES = {
    "orders_fact": (
        "Commit a1b2c3d 'Update amount_usd to include tax per new payments API' — transforms/orders_fact.sql"
    ),
    "users_dim": "Commit f9e8d7c 'Switch signup_country to geo-IP numeric codes' — transforms/users_dim.sql",
}


def get_table_stats(table: str) -> dict:
    return {"table": table, "columns": _CURRENT.get(table, {}).get("columns", {})}


def get_baseline_stats(table: str) -> dict:
    return {"table": table, "columns": _BASELINES.get(table, {}).get("columns", {})}


def get_pipeline_logs(table: str) -> str:
    return _PIPELINE_LOGS.get(table, f"No logs found for {table}")


def get_recent_code_changes(table: str) -> str:
    return _CODE_CHANGES.get(table, f"No recent commits found for {table}")


def apply_fix(table: str, fix_type: str, anomaly: dict) -> bool:
    print(f"    [mock apply] '{fix_type}' on {table}.{anomaly.get('column')}")
    return True
