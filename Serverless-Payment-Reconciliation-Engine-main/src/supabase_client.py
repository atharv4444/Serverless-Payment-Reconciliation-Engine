"""Compatibility wrapper for the repository base client."""

from __future__ import annotations

from repositories.base_repository import SupabaseOperationError, get_supabase_client, run_with_retry

__all__ = ["SupabaseOperationError", "get_supabase_client", "run_with_retry"]
