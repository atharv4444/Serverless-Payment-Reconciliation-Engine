"""Compatibility helpers for legacy imports.

This module intentionally does not expose a Lambda entry point anymore.
`lambda_function.lambda_handler` is the single supported Lambda entry point.
"""

from __future__ import annotations

from typing import Any

from services.reconciliation_service import reconcile_transaction


def process_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for record in records:
        results.append(reconcile_transaction(record))
    return results
