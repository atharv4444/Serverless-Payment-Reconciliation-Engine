"""Compatibility wrapper for the refactored reconciliation service."""

from __future__ import annotations

from typing import Any

from services.reconciliation_service import reconcile_transaction


def process_transaction(event_body: dict[str, Any]) -> dict[str, Any]:
    return reconcile_transaction(event_body)
