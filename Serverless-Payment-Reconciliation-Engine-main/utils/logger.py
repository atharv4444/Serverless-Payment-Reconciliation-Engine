"""Structured logging helpers."""

from __future__ import annotations

import json
import logging
from typing import Any


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logging.basicConfig(level=logging.INFO)
    logger.setLevel(logging.INFO)
    return logger


def log_event(logger: logging.Logger, level: str, message: str, **fields: Any) -> None:
    payload = {"message": message, **fields}
    log_method = getattr(logger, level.lower(), logger.info)
    log_method(json.dumps(payload, default=str, sort_keys=True))
