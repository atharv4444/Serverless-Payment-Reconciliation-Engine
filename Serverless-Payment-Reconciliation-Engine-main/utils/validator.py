"""Input validation helpers for webhook events."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def require_string(source: dict[str, Any], key: str) -> str:
    value = source.get(key)
    if value is None or str(value).strip() == "":
        raise ValueError(f"Missing required string field '{key}'.")
    return str(value)


def require_decimal(source: dict[str, Any], key: str) -> Decimal:
    value = source.get(key)
    if value is None:
        raise ValueError(f"Missing required decimal field '{key}'.")

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid decimal value for '{key}': {value}") from exc


def validate_event_payload(payload: dict[str, Any]) -> dict[str, Any]:
    event_id = require_string(payload, "event_id")
    transaction_id = require_string(payload, "provider_txn_id")
    amount = require_decimal(payload, "amount_captured")

    normalized = dict(payload)
    if "order_reference" not in normalized and "order_id" in normalized:
        normalized["order_reference"] = normalized["order_id"]
    normalized["event_id"] = event_id
    normalized["provider_txn_id"] = transaction_id
    normalized["amount_captured"] = str(amount)
    normalized["order_reference"] = require_string(normalized, "order_reference")
    normalized["currency"] = require_string(normalized, "currency").upper()
    return normalized
