"""Environment-backed application settings."""

from __future__ import annotations

import os


SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
TRANSACTION_TABLE = os.getenv("TRANSACTION_TABLE", "gateway_transactions")
ORDER_TABLE = os.getenv("ORDER_TABLE", "orders")
AUDIT_LOG_TABLE = os.getenv("AUDIT_LOG_TABLE", "audit_logs")
IDEMPOTENCY_TABLE = os.getenv("IDEMPOTENCY_TABLE", "processed_events")
HIGH_RISK_AMOUNT = os.getenv("HIGH_RISK_AMOUNT", "10000.00")
