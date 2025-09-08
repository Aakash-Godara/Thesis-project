# Data Contract: `forecasts` (v1.0.0)

**Purpose**: Model forecast outputs for panel power, used by UI and optimizer.

**Table**: `forecasts`  
**PK**: (`ts`, `panel_id`, `horizon_min`, `model_name`)  
**Time**: `ts` in UTC `timestamptz` (forecasted target timestamp).

## Columns

| Name         | Type     | Units | Nullable | Rules / Range                      | Example |
|--------------|----------|-------|----------|------------------------------------|---------|
| ts           | datetime | UTC   | NO       | ISO-8601 Z                         | `2025-01-15T12:05:00Z` |
| panel_id     | string   | —     | NO       | non-empty                          | `A` |
| horizon_min  | integer  | min   | NO       | ≥ 0                                | `15` |
| power_pred_w | number   | W     | NO       | ≥ 0                                | `132.4` |
| model_name   | string   | —     | NO       | e.g., `naive`, `nhits`, `nbeats`   | `naive` |
| model_ver    | string   | —     | YES      | semver string                      | `1.0.0` |
| created_at   | datetime | UTC   | NO       | server-set, `now()` UTC            | `2025-01-15T12:00:10Z` |

## Change Control

- **Version**: `1.0.0`. Add fields like prediction intervals as minor versions.
