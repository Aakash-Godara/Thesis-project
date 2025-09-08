#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, Any, List

import sys as _sys
ROOT = Path(__file__).resolve().parents[1]
_sys.path.append(str(ROOT / "apps" / "api-gateway"))
from app.schemas.ingest import PanelIngestRecord, WeatherIngestRecord  # noqa: E402


def read_csv(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", newline="") as f:
        return list(csv.DictReader(f))


def normalize(row: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k, v in row.items():
        if v is None or v == "":
            out[k] = None
            continue
        if k in ("ts", "panel_id"):
            out[k] = v
        else:
            try:
                out[k] = float(v)
            except Exception:
                out[k] = v
    return out


def main():
    ap = argparse.ArgumentParser(description="Validate CSV against EMS data contracts (Pydantic)")
    ap.add_argument("file", type=str)
    ap.add_argument("--type", choices=["panel", "weather"], required=True)
    ap.add_argument("--validate-only", action="store_true", help="Exit code 1 if invalid rows exist")
    args = ap.parse_args()

    rows = [normalize(r) for r in read_csv(Path(args.file))]

    Model = PanelIngestRecord if args.type == "panel" else WeatherIngestRecord

    bad = 0
    for idx, r in enumerate(rows):
        try:
            Model.model_validate(r)
        except Exception as e:
            print(f"[INVALID] row {idx}: {e}")
            bad += 1

    if bad == 0:
        print("[OK] CSV matches contract")
        sys.exit(0 if args.validate_only else 0)
    else:
        print(f"[FAIL] {bad} invalid row(s)")
        sys.exit(1 if args.validate_only else 0)


if __name__ == "__main__":
    main()
