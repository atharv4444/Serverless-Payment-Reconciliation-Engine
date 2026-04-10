"""Webhook event processing state constants."""

from __future__ import annotations


class EventStatus:
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
