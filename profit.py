"""Data for the Profit calculator: the ranking curve of the UNSEEN test customers of a two-class model."""
import json

import numpy as np
import pandas as pd

from registry import CI, PROFIT, PROFIT_MODELS


def payload(name):
    """None for models without a calculator; {'available': False,...} if scores are not generated yet."""
    if name not in PROFIT_MODELS:
        return None
    folder = CI / "outputs" / name
    f = folder / "test_scores.csv"
    base = {"key": name, "labels": PROFIT[name]}
    if not f.exists():
        return {**base, "available": False}
    d = pd.read_csv(f)
    y = d["y_true"].to_numpy(int)
    s = d["score"].to_numpy(float)
    order = np.argsort(-s, kind="stable")            # highest score first
    y, s = y[order], s[order]
    n, pos = len(y), int(y.sum())
    cum = np.concatenate([[0], np.cumsum(y)])
    share = list(range(101))
    # exact fraction n*k/100 of the customers (linear between neighbours), so small test sets are not rounded
    # into impossible values (more targets found than customers contacted)
    pos_at = [n * k / 100 for k in share]
    found = [round(float(np.interp(c, np.arange(n + 1), cum)) / pos, 8) if pos else 0.0 for c in pos_at]
    cutoff = [None if c == 0 else round(float(s[int(np.ceil(c)) - 1]), 4) for c in pos_at]
    meta = json.loads((folder / "test_scores.json").read_text()) if (folder / "test_scores.json").exists() else {}
    return {**base, "available": True, "n_test": n, "positives": pos, "pos_rate": pos / n, "share": share,
            "found": found, "cutoff": cutoff, "model": meta.get("model"), "noisy": n < 200}
