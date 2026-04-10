"""Persistence helpers for transaction and order records."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from config.settings import AUDIT_LOG_TABLE, ORDER_TABLE, TRANSACTION_TABLE
from repositories.base_repository import SupabaseOperationError, get_supabase_client, run_with_retry


class DuplicateTransactionError(RuntimeError):
    """Raised when a provider transaction id already exists."""


def get_transaction_by_id(transaction_id: str) -> dict[str, Any] | None:
    client = get_supabase_client()

    def operation() -> Any:
        return (
            client.table(TRANSACTION_TABLE)
            .select("*")
            .eq("provider_txn_id", transaction_id)
            .limit(1)
            .execute()
        )

    response = run_with_retry(operation, f"get_transaction_by_id:{transaction_id}")
    data = getattr(response, "data", None) or []
    return data[0] if data else None


def create_transaction(
    transaction_id: str,
    order_reference: str,
    amount_captured: Decimal,
    currency: str,
    metadata: dict[str, Any],
    status: str,
) -> dict[str, Any]:
    client = get_supabase_client()
    payload = {
        "provider_txn_id": transaction_id,
        "order_reference": order_reference,
        "amount_captured": str(amount_captured),
        "currency": currency,
        "metadata": metadata,
        "status": status,
    }

    def operation() -> Any:
        return client.table(TRANSACTION_TABLE).insert(payload).execute()

    try:
        response = run_with_retry(operation, f"create_transaction:{transaction_id}")
    except SupabaseOperationError as exc:
        if _is_duplicate_key_error(exc):
            raise DuplicateTransactionError(
                f"Transaction '{transaction_id}' has already been processed."
            ) from exc
        raise

    data = getattr(response, "data", None) or []
    return data[0] if data else payload


def update_transaction_status(transaction_id: str, status: str) -> None:
    client = get_supabase_client()

    def operation() -> Any:
        return (
            client.table(TRANSACTION_TABLE)
            .update({"status": status})
            .eq("provider_txn_id", transaction_id)
            .execute()
        )

    run_with_retry(operation, f"update_transaction_status:{transaction_id}:{status}")


def get_order_by_reference(order_reference: str) -> dict[str, Any] | None:
    client = get_supabase_client()

    def operation() -> Any:
        return (
            client.table(ORDER_TABLE)
            .select("*")
            .eq("order_reference", order_reference)
            .limit(1)
            .execute()
        )

    response = run_with_retry(operation, f"get_order_by_reference:{order_reference}")
    data = getattr(response, "data", None) or []
    return data[0] if data else None
def update_order_status(order_id: str, status: str) -> None:
    client = get_supabase_client()

    def operation() -> Any:
        return client.table(ORDER_TABLE).update({"status": status}).eq("id", order_id).execute()

    run_with_retry(operation, f"update_order_status:{order_id}:{status}")


def upsert_audit_log(order_id: str | None, transaction_id: str, reasoning: dict[str, Any]) -> None:
    client = get_supabase_client()
    action_taken = f"FLAGGED_DISCREPANCY:{transaction_id}"

    def fetch_existing() -> Any:
        return (
            client.table(AUDIT_LOG_TABLE)
            .select("*")
            .eq("action_taken", action_taken)
            .limit(1)
            .execute()
        )

    existing_response = run_with_retry(fetch_existing, f"fetch_audit_log:{transaction_id}")
    existing_data = getattr(existing_response, "data", None) or []
    if existing_data:
        return

    payload = {
        "order_id": order_id,
        "action_taken": action_taken,
        "reasoning_by_ai": json.dumps(reasoning, ensure_ascii=True),
    }

    def insert_log() -> Any:
        return client.table(AUDIT_LOG_TABLE).insert(payload).execute()

    run_with_retry(insert_log, f"insert_audit_log:{transaction_id}")


def _is_duplicate_key_error(error: Exception) -> bool:
    current: BaseException | None = error
    while current is not None:
        message = str(current).lower()
        if "duplicate" in message or "already exists" in message or "unique" in message:
            return True
        current = current.__cause__
    return False
