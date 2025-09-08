#!/usr/bin/env python3
import pickle, os
from sklearn.ensemble import IsolationForest
import numpy as np

rng = np.random.default_rng(42)
normal = rng.normal(0, 1, size=(200,1))
spikes = np.array([[5.0],[6.0],[7.0]])
X = np.vstack([normal, spikes])

clf = IsolationForest(contamination=0.03, random_state=42)
clf.fit(X)

out = os.getenv("IFOREST_ARTIFACT_OUT", "data/artifacts/iforest_demo.pkl")
with open(out, "wb") as f:
    pickle.dump(clf, f)
print(f"Wrote {out}")
