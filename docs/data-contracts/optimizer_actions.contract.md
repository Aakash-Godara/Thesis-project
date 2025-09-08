# Data Contract: `optimizer_actions` (v1.0.0)

**Purpose**: Actions recommended by the optimizer (rules/MP/RL).

**Table**: `optimizer_actions`  
**PK**: (`ts`, `action_id`)  
**Time**: `ts` UTC `timestamptz` (action effective time).

## Columns

| Name        | Type     | Units | Nullable | Rules / Range                       | Example |
|-------------|----------|-------|----------|-------------------------------------|---------|
| ts          | datetime | UTC   | NO       | ISO-8601 Z                          | `2025-01-15T12:05:00Z` |
| action_id   | string   | —     | NO       | unique per action                   | `shed_load_A_1205` |
| kind        | string   | —     | NO       | e.g., `shed`, `shift`, `charge`     | `shift` |
| target      | string   | —     | YES      | e.g., device/panel name             | `heater_A` |
| magnitude   | number   | —     | YES      | domain-specific                      | `0.6` |
| rationale   | string   | —     | YES      | free text                            | `low CO₂ window 12:05-12:20` |
| created_at  | datetime | UTC   | NO       | server-set                           | `2025-01-15T12:00:05Z` |
