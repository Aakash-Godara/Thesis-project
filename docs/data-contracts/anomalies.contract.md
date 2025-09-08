# Data Contract: `anomalies` (v1.0.0)

**Purpose**: Persisted anomaly scores/flags for downstream UI and audit.

**Table**: `anomalies`  
**PK**: (`ts`, `panel_id`, `detector`)  
**Time**: `ts` UTC `timestamptz` (measurement time).

## Columns

| Name       | Type     | Units | Nullable | Rules / Range                 | Example |
|------------|----------|-------|----------|-------------------------------|---------|
| ts         | datetime | UTC   | NO       | ISO-8601 Z                    | `2025-01-15T12:00:00Z` |
| panel_id   | string   | —     | NO       | non-empty                     | `A` |
| detector   | string   | —     | NO       | `zscore` / `iforest`          | `zscore` |
| score      | number   | —     | NO       | real-valued                   | `3.1` |
| is_anomaly | boolean  | —     | NO       | true if outside threshold     | `true` |
| meta_json  | object   | —     | YES      | additional info (JSON)        | `{ "window": 24 }` |
