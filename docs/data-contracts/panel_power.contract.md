# Data Contract: `panel_power` (v1.0.0)

**Purpose**: Per-panel electrical output for PV panels (A, B, …) used for forecasting, carbon accounting, anomaly detection, and optimization.

**Table Mapping**
- **Table**: `panel_power`
- **Primary Key (PK)**: (`ts`, `panel_id`)
- **Time Column**: `ts` (stored as `timestamptz` in UTC)

## Columns

| Name        | Type      | Units  | Nullable | Rules / Range                                 | Example |
|-------------|-----------|--------|----------|-----------------------------------------------|---------|
| ts          | datetime  | UTC    | NO       | input Europe/London → store UTC; ISO-8601 Z   | `2025-03-30T00:30:00Z` |
| panel_id    | string    | —      | NO       | non-empty; e.g., `A`,`B`                      | `A`     |
| power_w     | number    | W      | NO       | **≥ 0**                                       | `123.4` |
| voltage_v   | number    | V      | YES      | ≥ 0 if present                                | `34.2`  |
| current_a   | number    | A      | YES      | ≥ 0 if present                                | `3.61`  |
| temperature_c | number  | °C     | YES      | realistic [-50, 90]                           | `38.1`  |

## Time Semantics

- Ingest accepts strings or datetimes. If timezone-naive, **assumed Europe/London** (BST/GMT).
- Stored in DB as **UTC `timestamptz`**.
- API responses encode timestamps as **ISO-8601 with `Z`**.

**DST example** (BST start 2025-03-30):
- Input (local): `2025-03-30 01:30:00` (Europe/London) → UTC: `2025-03-30T01:30:00Z` (before jump)
- Input (local): `2025-03-30 02:30:00` (skipped local wall time) → next valid local is `03:00`; parser rejects non-existent times.

## Quality Rules

- Duplicates by PK are **ignored** via `ON CONFLICT DO NOTHING`.
- `power_w` must be **≥ 0**.
- Optional fields (`voltage_v`, `current_a`, `temperature_c`) must be **≥ 0** where applicable and within realistic bounds.

## Change Control

- **Version**: `1.0.0`
- **Backwards compat**: Adding nullable columns is minor; changing types or tightening ranges is breaking.
- **Forward compat**: Consumers should ignore extra columns they don’t use (DB may add columns); API enforces `extra="forbid"` on ingest.
