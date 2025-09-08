#!/usr/bin/env python3
import json, os
out = os.getenv("FORECAST_ARTIFACT_OUT", "apps/model-forecast/app/artifacts/nhits_demo.json")
artifact = {"trend": 0.05, "bias": 0.2, "amp": 0.3, "period": 8}
with open(out, "w") as f:
    json.dump(artifact, f)
print(f"Wrote {out}")
