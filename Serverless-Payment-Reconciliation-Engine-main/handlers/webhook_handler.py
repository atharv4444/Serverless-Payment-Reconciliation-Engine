"""Webhook Lambda handler."""

from __future__ import annotations

import json
from typing import Any

from services.idempotency_service import (
    begin_event_processing,
    complete_event_processing,
    fail_event_processing,
)
from services.reconciliation_service import reconcile_transaction
from utils.logger import get_logger, log_event
from utils.validator import validate_event_payload

LOGGER = get_logger(__name__)


def handle_webhook(event: dict[str, Any], context: Any) -> dict[str, Any]:
    event_id: str | None = None
    reconciliation_completed = False
    try:
        payload = _parse_event_body(event)
        log_event(
            LOGGER,
            "info",
            "Received incoming webhook",
            event_id=payload.get("event_id"),
            provider_txn_id=payload.get("provider_txn_id"),
        )
        validated_payload = validate_event_payload(payload)
        event_id = validated_payload["event_id"]

        reservation = begin_event_processing(
            validated_payload["event_id"],
            validated_payload["provider_txn_id"],
        )
        if not reservation["accepted"]:
            log_event(
                LOGGER,
                "warning",
                "Duplicate event rejected",
                event_id=validated_payload["event_id"],
                provider_txn_id=validated_payload["provider_txn_id"],
                event_status=reservation["status"],
            )
            return _response(
                409,
                {
                    "status": "duplicate_event",
                    "event_id": validated_payload["event_id"],
                    "provider_txn_id": validated_payload["provider_txn_id"],
                    "event_status": reservation["status"],
                },
            )

        result = reconcile_transaction(validated_payload)
        reconciliation_completed = True
        complete_event_processing(validated_payload["event_id"])
        return _response(
            200,
            {
                "status": "processed",
                "event_id": validated_payload["event_id"],
                "provider_txn_id": validated_payload["provider_txn_id"],
                "result": result,
            },
        )
    except ValueError as exc:
        log_event(LOGGER, "warning", "Validation error", error=str(exc))
        return _response(400, {"error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        if event_id and not reconciliation_completed:
            try:
                fail_event_processing(event_id, str(exc))
            except Exception as status_exc:  # noqa: BLE001
                log_event(
                    LOGGER,
                    "error",
                    "Failed to update event status after processing error",
                    event_id=event_id,
                    error=str(status_exc),
                )
        log_event(LOGGER, "error", "Unhandled webhook failure", error=str(exc))
        return _response(500, {"error": "System failure"})


def _parse_event_body(event: dict[str, Any]) -> dict[str, Any]:
    body = event.get("body", {})
    if isinstance(body, dict):
        return body
    if not body:
        return {}
    parsed = json.loads(body)
    if not isinstance(parsed, dict):
        raise ValueError("Webhook body must be a JSON object.")
    return parsed


def _response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return {"statusCode": status_code, "body": json.dumps(body)}
