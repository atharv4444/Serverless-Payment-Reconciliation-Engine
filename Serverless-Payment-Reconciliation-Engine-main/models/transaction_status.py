"""Transaction state constants."""

from __future__ import annotations


class TransactionStatus:
    INITIATED = "INITIATED"
    PROCESSING = "PROCESSING"
    MATCHED = "MATCHED"
    MISMATCH = "MISMATCH"
