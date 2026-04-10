"""Single Lambda entry point for payment reconciliation."""

from __future__ import annotations

from typing import Any

from handlers.webhook_handler import handle_webhook


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    return handle_webhook(event, context)
