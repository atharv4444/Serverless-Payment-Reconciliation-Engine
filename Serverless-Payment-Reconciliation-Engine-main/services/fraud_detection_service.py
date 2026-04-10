"""Rule-based fraud scoring for mismatched or repeated transactions."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from config.settings import HIGH_RISK_AMOUNT


def assess_transaction_risk(
    event_payload: dict[str, Any],
    *,
    existing_transaction: dict[str, Any] | None = None,
) -> dict[str, Any]:
    risk_score = 0
    reasons: list[str] = []

    amount = Decimal(str(event_payload.get("amount_captured", "0")))
    high_risk_threshold = _safe_decimal(HIGH_RISK_AMOUNT, fallback=Decimal("10000.00"))
    if amount >= high_risk_threshold:
        risk_score += 60
        reasons.append("large_amount")

    if existing_transaction is not None:
        risk_score += 40
        reasons.append("repeated_transaction")

    if event_payload.get("currency") != (event_payload.get("expected_currency") or event_payload.get("currency")):
        risk_score += 20
        reasons.append("currency_mismatch")

    return {
        "risk_score": min(risk_score, 100),
        "risk_flag": risk_score >= 60,
        "reasons": reasons,
    }


def _safe_decimal(value: Any, *, fallback: Decimal) -> Decimal:
    try:
        return Decimal(str(value))
    except Exception:  # noqa: BLE001
        return fallback
