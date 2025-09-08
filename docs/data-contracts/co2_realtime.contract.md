# Data Contract: `co2_realtime` (v1.0.0)

**Purpose**: Real-time grid carbon intensity snapshots for carbon-aware decisions.

**Table**: `co2_realtime`  
**PK**: (`ts`, `region`)  
**Time**: `ts` UTC `timestamptz`.

## Columns

| Name        | Type     | Units | Nullable | Rules / Range                 | Example |
|-------------|----------|-------|----------|-------------------------------|---------|
| ts          | datetime | UTC   | NO       | ISO-8601 Z                    | `2025-01-15T12:00:00Z` |
| region      | string   | —     | NO       | e.g., `GB`                    | `GB` |
| intensity_gco2_kwh | number | gCO₂/kWh | NO | ≥ 0                         | `142.0` |
| source      | string   | —     | YES      | provider id                   | `local` |
