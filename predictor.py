"""Loads the saved models and turns one customer into: segment, probabilities, reasons."""
import json
import math
import sys
import threading

import joblib
import numpy as np
import pandas as pd

from registry import CI

# the saved pipelines refer to functions inside datasets.py, so it must be importable
sys.path.insert(0, str(CI))
import datasets  # noqa: E402,F401

SPECS = json.loads((CI.parent / "form_specs.json").read_text(encoding="utf-8"))
_bundles, _lock = {}, threading.Lock()


class ModelUnavailable(Exception):
    pass


def get_bundle(name):
    with _lock:
        if name not in _bundles:
            try:
                _bundles[name] = joblib.load(CI / "outputs" / name / "model.joblib")
            except ModuleNotFoundError as e:   # e.g. catboost not installed
                raise ModelUnavailable(
                    f"The '{name}' model needs the Python package '{e.name}'. "
                    f"Run: pip install -r requirements.txt") from e
        return _bundles[name]


def shown(v):
    """Human text for a value (28.0 -> 28)."""
    if isinstance(v, float):
        if math.isnan(v):
            return "unknown"
        return str(int(v)) if v.is_integer() else f"{v:,.2f}"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}" if abs(int(v)) >= 10000 else str(int(v))
    return str(v)


def parse_inputs(name, values):
    """Form values -> (row dict, warnings, errors).  Never trusts the browser."""
    spec = SPECS[name]
    row, warns, errs = {}, [], {}
    for f in spec["fields"]:
        c, raw = f["name"], values.get(f["name"])
        blank = raw is None or str(raw).strip() == ""
        if f.get("auto") and blank and name == "telecom":      # TotalCharges = tenure x monthly charges
            try:
                row[c] = round(float(values["tenure"]) * float(values["MonthlyCharges"]), 2)
            except (KeyError, TypeError, ValueError):
                pass                                          # tenure / monthly charges errors are reported on their own fields
            if c in row:
                continue
        if f["kind"] == "select":
            if blank:
                if f["missing"] > 0:
                    row[c] = np.nan
                    continue
                raw = str(f["choices"].index(f["default"]))
            try:
                row[c] = f["choices"][int(raw)]
                if int(raw) < 0:
                    raise IndexError
            except (ValueError, IndexError):
                errs[c] = "Choose one of the listed options."
        else:
            if blank:
                if f["missing"] > 0:
                    row[c] = np.nan
                elif not f.get("auto"):
                    errs[c] = "This field is required."
                continue
            try:
                v = float(raw)
                if not math.isfinite(v):
                    raise ValueError
            except ValueError:
                errs[c] = "Enter a valid number."
                continue
            if f["min"] >= 0 and v < 0:
                errs[c] = "Must be 0 or more."
                continue
            v = int(round(v)) if f["int"] else v
            if v < f["min"] or v > f["max"]:
                warns.append(f"{f['label']} = {shown(v)} is outside the range this model was trained on "
                             f"({shown(f['min'])} to {shown(f['max'])}), so treat the result with extra care.")
            row[c] = v
    return row, warns, errs


def to_frame(name, row):
    cols = SPECS[name]["columns"]
    data = {}
    for c in cols:
        v = row[c]
        if isinstance(v, float) and math.isnan(v):
            # blanks stay "missing"; text columns need object dtype so the imputer treats them as text
            is_text = next(f for f in SPECS[name]["fields"] if f["name"] == c)["kind"] == "select"
            data[c] = pd.Series([np.nan], dtype=object if is_text else float)
        else:
            data[c] = [v]
    return pd.DataFrame(data)[cols]


def read_profile(name):
    p = pd.read_csv(CI / "outputs" / name / "segment_profiles.csv", index_col=0)
    return p


def predict(name, row):
    b = get_bundle(name)
    model, classes, cols, bg = b["model"], b["classes"], b["columns"], b["background"]
    X = to_frame(name, row)
    P = model.predict_proba(X)[0]
    thr = b.get("threshold")
    best = int(P[1] >= thr) if thr is not None else int(P.argmax())

    # Reasons: how much does the winning probability fall when one trait takes the values of
    # typical (background) customers instead?  Positive = this trait pushes toward the result.
    nb = len(bg)
    blocks = []
    for c in cols:
        rep = X.loc[X.index.repeat(nb)].reset_index(drop=True)
        rep[c] = bg[c].values
        blocks.append(rep)
    Q = model.predict_proba(pd.concat(blocks, ignore_index=True)).reshape(len(cols), nb, -1).mean(1)
    effect = P[best] - Q[:, best]
    labels = {f["name"]: f["label"] for f in SPECS[name]["fields"]}
    order = np.argsort(-np.abs(effect))[:8]
    factors = [{"feature": labels[cols[j]], "value": shown(row[cols[j]]), "effect": float(effect[j])}
               for j in order]

    order_p = np.argsort(-P)
    return {
        "classes": classes, "probs": [float(p) for p in P], "best": best, "predicted": classes[best],
        "threshold": None if thr is None else float(thr), "factors": factors,
        "runner_up": classes[int(order_p[1])] if len(classes) > 2 else None,
    }


def profile_table(name, row, result):
    """Typical value of every segment next to this customer, for the most important traits."""
    prof = read_profile(name)
    classes = result["classes"]
    fields = sorted(SPECS[name]["fields"], key=lambda f: -f["importance"])[:6]
    rows = []
    for f in fields:
        c = f["name"]
        cust = row[c]
        cells, vals = [], []
        for cl in classes:
            txt = str(prof.loc[c, cl]) if c in prof.index else "-"
            cells.append({"text": txt, "hit": False})
            try:
                vals.append(float(txt))
            except ValueError:
                vals.append(None)
        if f["kind"] == "select":
            for cell in cells:
                if cell["text"].split(" (")[0] == shown(cust):
                    cell["hit"] = True
        elif not (isinstance(cust, float) and math.isnan(cust)):
            near = [(abs(v - cust), i) for i, v in enumerate(vals) if v is not None]
            if near:
                cells[min(near)[1]]["hit"] = True
        rows.append({"feature": f["label"], "you": shown(cust), "cells": cells})
    size = [str(prof.loc["customers", cl]).replace(".0", "") if "customers" in prof.index else "-" for cl in classes]
    return {"classes": classes, "rows": rows, "sizes": size}


def numeric_compare(name, row, result):
    """Segment medians vs this customer for up to 3 numeric traits (for the comparison chart)."""
    prof = read_profile(name)
    out = []
    for f in sorted(SPECS[name]["fields"], key=lambda f: -f["importance"]):
        if f["kind"] != "number" or f["name"] not in prof.index:
            continue
        cust = row[f["name"]]
        if isinstance(cust, float) and math.isnan(cust):
            continue
        try:
            meds = [float(prof.loc[f["name"], cl]) for cl in result["classes"]]
        except ValueError:
            continue
        out.append({"label": f["label"], "you": float(cust), "medians": meds})
        if len(out) == 3:
            break
    return out
