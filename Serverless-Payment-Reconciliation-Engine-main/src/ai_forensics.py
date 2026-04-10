"""Deprecated compatibility wrapper around the rule-based fraud service."""

from __future__ import annotations

from typing import Any

from services.fraud_detection_service import assess_transaction_risk

def analyze_discrepancy(
    internal_order: dict[str, Any],
    gateway_event: dict[str, Any],
) -> dict[str, Any]:
    existing_transaction = internal_order if internal_order.get("provider_txn_id") else None
    report = assess_transaction_risk(gateway_event, existing_transaction=existing_transaction)
    return {
        "discrepancy_type": "RISK_ASSESSED",
        "explanation": f"Rule-based assessment completed with score {report['risk_score']}.",
        "suggested_action": "MANUAL_REVIEW" if report["risk_flag"] else "ALLOW",
        **report,
    }
