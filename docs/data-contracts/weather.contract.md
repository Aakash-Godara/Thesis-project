# Data Contract: `weather` (v1.0.0)

**Purpose**: Time-aligned environmental conditions from the rooftop weather station to contextualize PV output and feed forecasting/anomaly models.

**Table**: `weather`  
**PK**: (`ts`)  
**Time**: `ts` stored as UTC `timestamptz`.

## Columns

| Name                  | Type     | Units   | Nullable | Rules / Range                                     | Example |
|-----------------------|----------|---------|----------|---------------------------------------------------|---------|
| ts                    | datetime | UTC     | NO       | input Europe/London → store UTC; ISO-8601 Z       | `2025-01-15T12:00:00Z` |
| irradiance_wm2        | number   | W/m²    | NO       | can be negative at night; typically [-20, 1300]   | `845.2` |
| temperature_c         | number   | °C      | NO       | realistic [-50, 60]                               | `12.3`  |
| wind_speed_ms         | number   | m/s     | YES      | ≥ 0                                               | `4.2`   |
| relative_humidity_pct | number   | %       | YES      | [0, 100]                                          | `63.5`  |

## Time Semantics

- Naive inputs assumed Europe/London; stored UTC.
- API returns ISO-8601 `Z`.

**DST example** (BST end 2025-10-26):
- Local `2025-10-26 01:30:00` is ambiguous; parser resolves to **first occurrence** unless an explicit offset is provided.

## Quality Rules

- `irradiance_wm2` may be negative at night.
- `temperature_c` must be realistic [-50, 60].
- Optional fields must respect ranges when present.
- Duplicate `ts` entries are ignored (`ON CONFLICT DO NOTHING`).

## Change Control

- **Version**: `1.0.0`  
- Backward-compatible: adding nullable fields; Breaking: renaming or tightening ranges.
