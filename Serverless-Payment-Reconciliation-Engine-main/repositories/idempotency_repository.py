"""Persistence helpers for processed webhook events."""

from __future__ import annotations

from typing import Any

from config.settings import IDEMPOTENCY_TABLE
from repositories.base_repository import SupabaseOperationError, get_supabase_client, run_with_retry


class DuplicateEventError(RuntimeError):
    """Raised when an event id already exists in the idempotency store."""


def get_event_by_id(event_id: str) -> dict[str, Any] | None:
    client = get_supabase_client()

    def operation() -> Any:
        return client.table(IDEMPOTENCY_TABLE).select("*").eq("event_id", event_id).limit(1).execute()

    response = run_with_retry(operation, f"get_event_by_id:{event_id}")
    data = getattr(response, "data", None) or []
    return data[0] if data else None


def create_processed_event(event_id: str, transaction_id: str, *, status: str) -> dict[str, Any]:
    client = get_supabase_client()
    payload = {
        "event_id": event_id,
        "provider_txn_id": transaction_id,
        "status": status,
    }

    def operation() -> Any:
        return client.table(IDEMPOTENCY_TABLE).insert(payload).execute()

    try:
        response = run_with_retry(operation, f"create_processed_event:{event_id}")
    except SupabaseOperationError as exc:
        if _is_duplicate_key_error(exc):
            raise DuplicateEventError(f"Event '{event_id}' has already been processed.") from exc
        raise

    data = getattr(response, "data", None) or []
    return data[0] if data else payload


def update_processed_event(
    event_id: str,
    *,
    status: str,
    error_message: str | None = None,
) -> None:
    client = get_supabase_client()
    payload: dict[str, Any] = {"status": status}
    if error_message is not None:
        payload["error_message"] = error_message

    def operation() -> Any:
        return client.table(IDEMPOTENCY_TABLE).update(payload).eq("event_id", event_id).execute()

    run_with_retry(operation, f"update_processed_event:{event_id}:{status}")


def _is_duplicate_key_error(error: Exception) -> bool:
    current: BaseException | None = error
    while current is not None:
        message = str(current).lower()
        if "duplicate" in message or "already exists" in message or "unique" in message:
            return True
        current = current.__cause__
    return False
