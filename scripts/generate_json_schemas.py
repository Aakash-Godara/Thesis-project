#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "apps" / "api-gateway"))

from app.schemas import ingest as models  # noqa: E402


OUT_DIR = ROOT / "docs" / "data-contracts" / "schemas"
MAP = {
    "panel_power.schema.json": models.PanelIngestRecord,
    "weather.schema.json": models.WeatherIngestRecord,
    "forecasts.schema.json": models.ForecastRecord,
    "anomalies.schema.json": models.AnomalyRecord,
    "co2_realtime.schema.json": models.CO2RealtimeRecord,
    "optimizer_actions.schema.json": models.OptimizerActionRecord,
}


def write_schemas():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fname, Model in MAP.items():
        schema = Model.model_json_schema()
        schema["$id"] = f"https://ems.local/schemas/{fname}"
        (OUT_DIR / fname).write_text(json.dumps(schema, indent=2) + "\n")


def check_in_sync() -> int:
    mismatches = []
    for fname, Model in MAP.items():
        generated = json.dumps(Model.model_json_schema() | {"$id": f"https://ems.local/schemas/{fname}"}, indent=2) + "\n"
        path = OUT_DIR / fname
        if not path.exists():
            mismatches.append(fname + " (missing)")
            continue
        if path.read_text() != generated:
            mismatches.append(fname)
    if mismatches:
        print("[contracts-validate] Out of sync files:")
        for f in mismatches:
            print(" -", f)
        return 1
    print("[contracts-validate] All schemas in sync.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Validate on-disk schemas match models")
    args = ap.parse_args()
    if args.check:
        sys.exit(check_in_sync())
    else:
        write_schemas()
        print("[contracts-gen] Schemas written to", OUT_DIR)


if __name__ == "__main__":
    main()
