"""Idempotency checks for incoming webhook events."""

from __future__ import annotations

from models.event_status import EventStatus
from repositories.idempotency_repository import (
    DuplicateEventError,
    create_processed_event,
    get_event_by_id,
    update_processed_event,
)


def begin_event_processing(event_id: str, transaction_id: str) -> dict[str, str | bool]:
    existing = get_event_by_id(event_id)
    if existing is not None:
        status = str(existing.get("status", EventStatus.COMPLETED))
        return {"accepted": False, "status": status}

    try:
        create_processed_event(
            event_id,
            transaction_id,
            status=EventStatus.PROCESSING,
        )
    except DuplicateEventError:
        existing = get_event_by_id(event_id)
        status = str(existing.get("status", EventStatus.COMPLETED)) if existing else EventStatus.COMPLETED
        return {"accepted": False, "status": status}

    return {"accepted": True, "status": EventStatus.PROCESSING}


def complete_event_processing(event_id: str) -> None:
    update_processed_event(event_id, status=EventStatus.COMPLETED, error_message=None)


def fail_event_processing(event_id: str, error_message: str) -> None:
    update_processed_event(event_id, status=EventStatus.FAILED, error_message=error_message)
