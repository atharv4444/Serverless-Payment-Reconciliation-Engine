# Serverless Payment Reconciliation Engine Overview

## What This Project Is

This project is a serverless payment reconciliation system built around AWS Lambda, Amazon SQS, Supabase, and OpenAI. Its job is to receive payment webhook events from a payment provider, store or update the related order in a database, and then reconcile the incoming payment against the internal order record.

If the payment matches the internal order, the order is marked as `RECONCILED`. If it does not match, the order is marked as `FLAGGED` and an AI-generated discrepancy report is written to an audit log for manual review.

## High-Level Architecture

The system is split into two main serverless stages:

1. Webhook receiver Lambda
   - Entry file: `lambda_function.py`
   - Accepts incoming webhook payloads.
   - Writes a pending order record into Supabase.
   - Pushes a normalized payment event into an SQS queue.

2. Reconciliation worker Lambda
   - Entry file: `src/lambda_handler.py`
   - Triggered by SQS messages.
   - Reconciles each payment event against the internal order in Supabase.
   - Marks successful matches as `RECONCILED`.
   - Marks mismatches as `FLAGGED` and generates an AI forensic explanation.

This design decouples webhook ingestion from reconciliation processing, which makes the system more resilient and easier to scale.

## End-to-End Flow

1. A payment provider sends a webhook event.
2. `lambda_function.py` validates the payload and extracts the order reference.
3. The order is upserted into the `orders` table with status `PENDING`.
4. The event is normalized and sent to Amazon SQS.
5. `src/lambda_handler.py` receives one or more SQS records.
6. Each record is parsed and passed to `process_transaction()` in `src/reconciliation_engine.py`.
7. The engine checks whether the `provider_txn_id` was already processed.
8. It loads the internal order by `order_reference`.
9. It compares amount and currency.
10. If everything matches:
    - the order is updated to `RECONCILED`
    - the gateway transaction is inserted as an idempotency marker
11. If there is a mismatch or missing order:
    - OpenAI is used to generate a discrepancy explanation
    - the order is updated to `FLAGGED` when present
    - an audit log is written
    - the gateway transaction is still inserted to prevent duplicate processing

## Project Structure

```text
Serverless-Payment-Reconciliation-Engine-main/
|-- .gitignore
|-- lambda_function.py
|-- requirements.txt
|-- simulate_payments.py
|-- scripts/
|   `-- simulate_webhook.py
+-- src/
    |-- ai_forensics.py
    |-- lambda_handler.py
    |-- reconciliation_engine.py
    `-- supabase_client.py
```

## File-by-File Responsibility

### `lambda_function.py`

This is the webhook receiver Lambda.

Responsibilities:
- accepts the incoming webhook body
- validates that an order identifier exists
- stores the order in Supabase with status `PENDING`
- normalizes the payload shape
- pushes the event to SQS for asynchronous processing

Environment variables used:
- `QUEUE_URL`
- `SUPABASE_URL`
- `SUPABASE_KEY`

### `src/lambda_handler.py`

This is the SQS-triggered worker Lambda.

Responsibilities:
- receives SQS event batches
- parses each record body as JSON
- passes each event into the reconciliation engine
- intentionally fails the Lambda invocation on hard errors so SQS can retry or route to a DLQ

This file acts mainly as the queue-processing entrypoint.

### `src/reconciliation_engine.py`

This is the core business logic of the project.

Responsibilities:
- validates required fields such as transaction id, order reference, currency, and captured amount
- checks whether a gateway transaction was already processed
- fetches the matching internal order from Supabase
- compares amount and currency with a small reconciliation tolerance
- updates order status to `RECONCILED` or `FLAGGED`
- inserts gateway transactions for idempotency
- writes discrepancy audit logs
- calls the AI forensics module when mismatches happen

Important behaviors:
- duplicate provider transaction ids are treated as safe no-ops
- database failures are raised instead of swallowed
- audit logging is designed to avoid duplicate discrepancy records on retries

### `src/ai_forensics.py`

This module generates a short AI-based discrepancy analysis using OpenAI.

Responsibilities:
- builds a compact audit prompt from the internal order and gateway event
- prioritizes currency mismatch as a high-severity issue
- requests a JSON-only response from the model
- returns a normalized report with:
  - `discrepancy_type`
  - `explanation`
  - `suggested_action`

Fallback behavior:
- if the OpenAI call fails, the system returns a safe default response that marks the issue for manual review

Environment variables used:
- `OPENAI_API_KEY`
- optional `OPENAI_MODEL` with default `gpt-4o-mini`

### `src/supabase_client.py`

This module centralizes database connectivity.

Responsibilities:
- lazily initializes a process-wide Supabase client
- reuses the client across Lambda invocations when possible
- wraps Supabase calls with retry logic
- retries transient errors such as timeouts, connection resets, 5xx responses, and rate limits

This improves Lambda efficiency and makes the reconciliation worker more robust.

### `scripts/simulate_webhook.py`

This is a local test helper that prints mock webhook payloads.

It can generate:
- a matching transaction
- a mismatched transaction
- both

This is useful for testing the reconciliation logic without relying on a real payment provider.

### `simulate_payments.py`

This is another test helper that sends webhook-like HTTP requests to an API endpoint.

It demonstrates:
- a successful match
- a mismatch
- an idempotency retry using the same transaction id

This is useful for quick end-to-end testing once the webhook API is deployed.

## External Services and Dependencies

From `requirements.txt`, the project depends on:

- `supabase`
  - for database access and table operations
- `requests`
  - for local simulation scripts
- `boto3`
  - for AWS SQS interactions
- `openai`
  - for AI-powered discrepancy analysis

## Expected Database Tables

Based on the code, the system expects these Supabase tables:

- `orders`
  - stores internal order records
  - includes fields like `id`, `order_reference`, `amount`, `currency`, and `status`

- `gateway_transactions`
  - stores processed payment transaction ids
  - used for idempotency and transaction tracking

- `audit_logs`
  - stores discrepancy review history
  - includes AI-generated reasoning

The code assumes `audit_logs.order_id` can be nullable for orphaned payment events.

## Core Strengths of the Design

- Serverless and scalable
  - webhook ingestion and reconciliation are separated cleanly
- Resilient
  - SQS provides buffering and retry behavior
- Idempotent
  - duplicate transaction ids are safely ignored
- Observable
  - mismatches are preserved in audit logs
- AI-assisted
  - discrepancy explanations can reduce manual investigation time

## Practical Notes

- There are two Lambda entrypoints, each serving a different stage of the pipeline.
- The project currently focuses on amount and currency checks, which is a good baseline for reconciliation.
- The local test scripts use slightly different sample order references and currencies, so they appear intended as demonstrations rather than a tightly integrated seeded test suite.
- To deploy this fully, AWS infrastructure, Supabase tables, and environment variables must all be configured correctly.

## Short Summary

This project is a compact event-driven reconciliation pipeline:

- Lambda 1 receives payment webhooks and stores pending orders
- SQS decouples ingestion from processing
- Lambda 2 reconciles payments against internal order records
- Supabase stores orders, transactions, and audit trails
- OpenAI explains discrepancies for flagged cases

Overall, it is a clean prototype of a modern serverless payment reconciliation engine with async processing, idempotency, and AI-assisted investigation.
