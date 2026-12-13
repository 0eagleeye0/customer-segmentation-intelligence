"""One-time helper for the Customer DNA page: how common is every value among ALL customers of a dataset?
Writes population_stats.json  (numbers: 101 quantiles;  categories: share of customers per value).

    python build_population_stats.py <folder that contains data/ and datasets.py>
"""
import json
import os
import sys

import numpy as np
import pandas as pd

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "customer_intelligence")
spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "form_specs.json"), encoding="utf-8"))
sys.path.insert(0, root)
os.chdir(root)
from datasets import load  # noqa: E402

out = {}
for name, sp in spec.items():
    df, X, y, classes = load(name)
    out[name] = {}
    for f in sp["fields"]:
        s = X[f["name"]]
        if f["kind"] == "number":
            s = pd.to_numeric(s, errors="coerce").dropna()
            out[name][f["name"]] = {"q": [float(v) for v in s.quantile(np.linspace(0, 1, 101))]}
        else:
            vc = s.dropna().value_counts(normalize=True)
            out[name][f["name"]] = {"share": {str(k.item() if hasattr(k, "item") else k): round(float(v), 5) for k, v in vc.items()}}
json.dump(out, open(os.path.join(os.path.dirname(root), "population_stats.json"), "w"), separators=(",", ":"))
print({n: len(v) for n, v in out.items()})
