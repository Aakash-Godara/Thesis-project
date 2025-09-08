#!/usr/bin/env python3
import json, os
out = os.getenv("FORECAST_ARTIFACT_OUT", "apps/model-forecast/app/artifacts/nbeats_demo.json")
artifact = {"a": 0.03, "b": 0.1, "c": 0.25, "P": 12}
with open(out, "w") as f:
    json.dump(artifact, f)
print(f"Wrote {out}")
