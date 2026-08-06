# Project Overview

## What this service is

The **DocuSign Master Service** pulls envelope/signing data out of a DocuSign account on demand, cleans it into flat tables, and uploads those tables to MinIO. Another system — the **Coordinator** — calls this service to start, monitor, cancel, and resume runs.

## What it is not

- Not a scheduler (no cron / “when to run”)
- Not a consumer of the finished data (no downstream analytics)
- Not a deduplication or change-detection engine
- Not a PII masking / redaction layer

## Core job (one sentence)

Given DocuSign credentials and a date range, authenticate → page through envelopes (and related recipients/documents/templates) while respecting rate limits → checkpoint progress → normalize to tables → upload Parquet to MinIO → report job status.

## Record types (v1)

- Envelopes
- Recipients
- Documents
- Templates

## Source of truth

Full requirements: [`DESIGN.md`](../DESIGN.md).
