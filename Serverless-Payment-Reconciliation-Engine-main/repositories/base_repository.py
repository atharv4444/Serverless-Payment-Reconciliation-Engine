"""Reusable Supabase client and retry helpers."""

from __future__ import annotations

import time
from threading import Lock
from typing import Any, Callable, TypeVar

from supabase import Client, create_client

from config.settings import SUPABASE_KEY, SUPABASE_URL
from utils.logger import get_logger, log_event

LOGGER = get_logger(__name__)
_CLIENT: Client | None = None
_CLIENT_LOCK = Lock()
_T = TypeVar("_T")


class SupabaseOperationError(RuntimeError):
    """Raised when a Supabase call fails after retrying transient failures."""


def get_supabase_client() -> Client:
    global _CLIENT

    if _CLIENT is not None:
        return _CLIENT

    with _CLIENT_LOCK:
        if _CLIENT is not None:
            return _CLIENT

        if not SUPABASE_URL or not SUPABASE_KEY:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be configured in the environment.")

        _CLIENT = create_client(SUPABASE_URL, SUPABASE_KEY)
        log_event(LOGGER, "info", "Initialized Supabase client")
        return _CLIENT


def run_with_retry(
    operation: Callable[[], _T],
    operation_name: str,
    *,
    max_attempts: int = 3,
    initial_delay_seconds: float = 0.5,
) -> _T:
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt == max_attempts or not _is_transient_error(exc):
                log_event(
                    LOGGER,
                    "error",
                    "Supabase operation failed",
                    operation_name=operation_name,
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error=str(exc),
                )
                raise SupabaseOperationError(
                    f"Supabase operation '{operation_name}' failed."
                ) from exc

            sleep_seconds = initial_delay_seconds * (2 ** (attempt - 1))
            log_event(
                LOGGER,
                "warning",
                "Retrying transient Supabase operation",
                operation_name=operation_name,
                attempt=attempt,
                max_attempts=max_attempts,
                retry_in_seconds=sleep_seconds,
                error=str(exc),
            )
            time.sleep(sleep_seconds)

    raise SupabaseOperationError(f"Supabase operation '{operation_name}' failed.") from last_error


def _is_transient_error(error: Exception) -> bool:
    message = str(error).lower()
    transient_markers = (
        "timeout",
        "timed out",
        "connection reset",
        "connection aborted",
        "connection refused",
        "temporar",
        "service unavailable",
        "bad gateway",
        "gateway timeout",
        "too many requests",
        "502",
        "503",
        "504",
        "429",
    )
    type_name = error.__class__.__name__.lower()
    return "timeout" in type_name or any(marker in message for marker in transient_markers)
