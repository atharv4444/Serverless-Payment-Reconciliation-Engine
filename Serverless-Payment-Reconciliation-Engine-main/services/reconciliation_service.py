"""Core payment reconciliation logic."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from models.transaction_status import TransactionStatus
from repositories.transaction_repository import (
    DuplicateTransactionError,
    create_transaction,
    get_order_by_reference,
    get_transaction_by_id,
    update_order_status,
    update_transaction_status,
    upsert_audit_log,
)
from services.fraud_detection_service import assess_transaction_risk
from utils.logger import get_logger, log_event

LOGGER = get_logger(__name__)
RECONCILIATION_TOLERANCE = Decimal("0.01")


def reconcile_transaction(event_payload: dict[str, Any]) -> dict[str, Any]:
    transaction_id = str(event_payload["provider_txn_id"])
    order_reference = str(event_payload["order_reference"])
    captured_amount = Decimal(str(event_payload["amount_captured"]))
    currency = str(event_payload["currency"]).upper()
    metadata = _normalize_metadata(event_payload.get("metadata"))

    log_event(
        LOGGER,
        "info",
        "Starting reconciliation",
        event_id=event_payload.get("event_id"),
        provider_txn_id=transaction_id,
        order_reference=order_reference,
    )

    existing_transaction = get_transaction_by_id(transaction_id)
    if existing_transaction:
        risk_report = assess_transaction_risk(event_payload, existing_transaction=existing_transaction)
        log_event(
            LOGGER,
            "warning",
            "Duplicate transaction detected",
            provider_txn_id=transaction_id,
            risk_score=risk_report["risk_score"],
        )
        return {
            "status": "duplicate_transaction",
            "transaction_status": str(
                existing_transaction.get("status", TransactionStatus.PROCESSING)
            ),
            "provider_txn_id": transaction_id,
            "risk": risk_report,
        }

    try:
        create_transaction(
            transaction_id=transaction_id,
            order_reference=order_reference,
            amount_captured=captured_amount,
            currency=currency,
            metadata=metadata,
            status=TransactionStatus.INITIATED,
        )
    except DuplicateTransactionError:
        existing_transaction = get_transaction_by_id(transaction_id) or {}
        risk_report = assess_transaction_risk(event_payload, existing_transaction=existing_transaction)
        log_event(
            LOGGER,
            "warning",
            "Concurrent duplicate transaction detected during insert",
            provider_txn_id=transaction_id,
            risk_score=risk_report["risk_score"],
        )
        return {
            "status": "duplicate_transaction",
            "transaction_status": str(
                existing_transaction.get("status", TransactionStatus.PROCESSING)
            ),
            "provider_txn_id": transaction_id,
            "risk": risk_report,
        }

    update_transaction_status(transaction_id, TransactionStatus.PROCESSING)

    order_record = get_order_by_reference(order_reference)
    if order_record is None:
        update_transaction_status(transaction_id, TransactionStatus.MISMATCH)
        risk_report = assess_transaction_risk(event_payload)
        upsert_audit_log(None, transaction_id, {"reason": "missing_transaction", **risk_report})
        log_event(
            LOGGER,
            "warning",
            "No internal order found for transaction",
            provider_txn_id=transaction_id,
            order_reference=order_reference,
        )
        return {
            "status": "missing_transaction",
            "transaction_status": TransactionStatus.MISMATCH,
            "provider_txn_id": transaction_id,
            "risk": risk_report,
        }

    order_amount = Decimal(str(order_record["amount"]))
    order_currency = str(order_record["currency"]).upper()
    amount_delta = abs(order_amount - captured_amount)
    matches = amount_delta <= RECONCILIATION_TOLERANCE and order_currency == currency

    event_for_risk = dict(event_payload)
    event_for_risk["expected_currency"] = order_currency

    if matches:
        update_order_status(order_record["id"], TransactionStatus.MATCHED)
        update_transaction_status(transaction_id, TransactionStatus.MATCHED)
        log_event(
            LOGGER,
            "info",
            "Transaction matched successfully",
            provider_txn_id=transaction_id,
            order_id=order_record["id"],
        )
        return {
            "status": "matched",
            "transaction_status": TransactionStatus.MATCHED,
            "provider_txn_id": transaction_id,
            "order_id": order_record["id"],
        }

    update_order_status(order_record["id"], TransactionStatus.MISMATCH)
    update_transaction_status(transaction_id, TransactionStatus.MISMATCH)
    risk_report = assess_transaction_risk(event_for_risk)
    upsert_audit_log(
        order_record["id"],
        transaction_id,
        {
            "reason": "amount_or_currency_mismatch",
            "order_amount": str(order_amount),
            "captured_amount": str(captured_amount),
            "order_currency": order_currency,
            "captured_currency": currency,
            **risk_report,
        },
    )
    log_event(
        LOGGER,
        "warning",
        "Transaction mismatch detected",
        provider_txn_id=transaction_id,
        order_id=order_record["id"],
        amount_delta=str(amount_delta),
    )
    return {
        "status": "mismatch",
        "transaction_status": TransactionStatus.MISMATCH,
        "provider_txn_id": transaction_id,
        "order_id": order_record["id"],
        "risk": risk_report,
    }


def _normalize_metadata(metadata: Any) -> dict[str, Any]:
    if metadata is None:
        return {}
    if isinstance(metadata, dict):
        return metadata
    return {"raw_metadata": metadata}
