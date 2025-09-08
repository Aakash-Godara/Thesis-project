# Data Contracts — EMS (Phase 13)

This directory defines **human-readable Markdown contracts** and **machine-validated JSON Schemas** for EMS core datasets:

- `panel_power`
- `weather`
- `forecasts`
- `anomalies`
- `co2_realtime`
- `optimizer_actions`

## What is a data contract?

A data contract is a versioned agreement that captures **purpose, schema, units, constraints, time semantics, and quality rules** for a dataset. Producers must adhere to the contract; consumers can trust consistent, well-specified data.

## Sources of truth

- **Pydantic models** in `apps/api-gateway/app/schemas/ingest.py` are the single source of truth.
- **JSON Schemas** in `./schemas/*.schema.json` are generated from those Pydantic models:
  ```bash
  make contracts-gen
  ```
- **Markdown** `*.contract.md` documents mirror the JSON Schemas and add narrative (purpose, change control, examples).

## Time semantics

- **Input**: Accept Europe/London (BST/GMT). Naive timestamps are assumed to be Europe/London.
- **Storage**: Convert to **UTC** and store in Postgres `timestamptz`.
- **API responses**: ISO-8601 with `Z` suffix.
- See each contract for conversion examples across DST transitions.

## Validation

- Gateway ingest endpoints validate each record strictly (`extra="forbid"`) and return **HTTP 400** with row-level errors for any invalid batch.
- CLI validation (no DB writes):
  ```bash
  python scripts/validate_csv.py data/samples/panel_power_sample.csv --type panel --validate-only
  ```

## Change management

- Track changes in `CHANGELOG.md` with semantic versioning for each dataset (e.g., `panel_power@1.0.0`).
- Backward-compatibility notes explain additive vs breaking deltas.
