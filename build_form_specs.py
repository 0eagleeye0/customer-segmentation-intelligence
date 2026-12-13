"""One-time helper: reads the training CSVs and writes form_specs.json
(the input fields of every model: type, choices, range, default).

    python build_form_specs.py ../customer_intelligence      # folder that holds data/ and datasets.py
"""
import json, re, sys
import numpy as np, pandas as pd

import os
root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "customer_intelligence")
sys.path.insert(0, root)
os.chdir(root)
from datasets import load

NAMES = ["automobile", "suv", "auto_insurance", "vehicle_insurance", "wholesale", "telecom"]
# numeric-looking columns that are really categories (the model treats them as text)
CODE_COLS = {"Region", "Region_Code", "Policy_Sales_Channel", "Driving_License", "Previously_Insured", "SeniorCitizen"}


def nice(c):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", c.replace("_", " "))
    return s[:1].upper() + s[1:]


def py(v):
    return v.item() if hasattr(v, "item") else v


specs = {}
for n in NAMES:
    df, X, y, classes = load(n)
    fi = pd.read_csv(f"outputs/{n}/feature_importance.csv", index_col=0).iloc[:, 0]
    fields = []
    for col in X.columns:
        s = X[col]
        if not pd.api.types.is_numeric_dtype(s):       # numbers stored as text (e.g. telecom TotalCharges)
            conv = pd.to_numeric(s, errors="coerce")
            if conv.notna().mean() > 0.95:
                s = conv
        num = pd.api.types.is_numeric_dtype(s) and col not in CODE_COLS
        f = {"name": col, "label": nice(col), "missing": int(s.isna().sum()),
             "importance": float(fi.get(col, 0.0))}
        if num:
            is_int = bool((s.dropna() == s.dropna().round()).all())
            f.update(kind="number", int=is_int, auto=(col == "TotalCharges"), min=py(s.min()), max=py(s.max()),
                     default=py(round(s.median(), 2)) if not is_int else int(s.median()),
                     step=1 if is_int else "any")
        else:
            vc = s.dropna().value_counts()
            vals = [py(v) for v in vc.index]
            if col in CODE_COLS:
                vals = sorted(vals, key=lambda v: float(v))
            f.update(kind="select", choices=vals, default=py(vc.index[0]),
                     numeric_codes=bool(pd.api.types.is_numeric_dtype(s)))
        fields.append(f)
    # the 6 most important inputs are shown first; the others sit under "More details"
    order = sorted(range(len(fields)), key=lambda i: -fields[i]["importance"])
    main = {fields[i]["name"] for i in order[:6]}
    for f in fields:
        f["main"] = f["name"] in main
    specs[n] = {"columns": list(X.columns), "fields": fields}
json.dump(specs, open("form_specs.json", "w"), indent=1, ensure_ascii=False)
print({k: (len(v["fields"]), [f["name"] for f in v["fields"] if f["main"]]) for k, v in specs.items()})
