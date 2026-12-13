"""Customer DNA profile of ONE customer: how typical or unusual each trait is among all customers of the dataset.
The result (code, profile label, distinctive traits) is saved in the visitor's history next to every prediction."""
import hashlib
import json
import math

import numpy as np

import predictor
from registry import BASE, STRATEGIES

STATS = json.loads((BASE / "population_stats.json").read_text(encoding="utf-8"))
HIGH, LOW, RARE_SHARE, MAX_CHOICES, SEG_TOL = 90, 10, 0.10, 12, 15

# short persona names (the strategy titles of the yes/no models are actions, not descriptions of a person)
PERSONA = {
    "suv": {"Buys SUV": "Likely SUV buyer", "No purchase": "Unlikely SUV buyer"},
    "auto_insurance": {"Responds": "Likely responder", "No response": "Unlikely responder"},
    "vehicle_insurance": {"Interested": "Interested driver", "Not interested": "Uninterested driver"},
    "wholesale": {"Horeca": "Hospitality-style buyer", "Retail": "Retail-style buyer"},
    "telecom": {"Churn": "At-risk customer", "Loyal": "Loyal customer"},
}


def pct_text(p):
    """'higher than 83% of customers' (never 0% or 100%)."""
    if p >= 50:
        return f"higher than {min(round(p), 99)}% of customers"
    return f"lower than {min(round(100 - p), 99)}% of customers"


def percentile(q, v):
    """Share (0-100) of customers whose value is at or below v, from 101 stored quantiles."""
    q = np.asarray(q, float)
    if v <= q[0]:
        return 0.0 if v < q[0] else float(np.searchsorted(q, v, "right") - 1) / 2
    if v >= q[-1]:
        return 100.0 if v > q[-1] else (float(np.searchsorted(q, v, "left")) + 100) / 2
    lo, hi = int(np.searchsorted(q, v, "left")), int(np.searchsorted(q, v, "right")) - 1
    if lo <= hi:
        return (lo + hi) / 2
    return hi + (v - q[hi]) / (q[lo] - q[hi])


def _nan(v):
    return isinstance(v, float) and math.isnan(v)


def build(name, row, res):
    """Genes (one per trait), uniqueness summary and the persona for a predicted customer."""
    stats, prof = STATS[name], predictor.read_profile(name)
    pred = res["predicted"]
    fields = sorted(predictor.SPECS[name]["fields"], key=lambda f: -f["importance"])
    genes = []
    for rank, f in enumerate(fields):
        c, v = f["name"], row[f["name"]]
        g = {"name": c, "label": f["label"], "value": predictor.shown(v), "key": rank < 3, "flag": None,
             "match": None, "eligible": False, "score": 0.0, "pct": None, "kind": f["kind"]}
        if _nan(v):
            g["detail"] = "left blank"
            genes.append(g); continue
        if f["kind"] == "number":
            q = stats[c]["q"]
            p = percentile(q, float(v)); g.update(pct=round(p, 1), eligible=True, score=abs(p - 50) / 50)
            g["flag"] = "high" if p >= HIGH else ("low" if p <= LOW else None)
            g["detail"] = pct_text(p)
            if c in prof.index and pred in prof.columns:
                try:
                    g["match"] = bool(abs(p - percentile(q, float(prof.loc[c, pred]))) <= SEG_TOL)
                except ValueError:
                    pass
        else:
            share = stats[c]["share"].get(str(v), 0.0)
            few = len(f["choices"]) <= MAX_CHOICES
            g.update(eligible=few, score=(1 - min(share, .5) / .5) if few else 0.0)
            g["flag"] = "rare" if (few and share < RARE_SHARE) else None
            g["detail"] = f"shared by {share * 100:.0f}% of customers"
            if c in prof.index and pred in prof.columns:
                g["match"] = str(prof.loc[c, pred]).split(" (")[0] == predictor.shown(v)
        genes.append(g)

    elig = [g for g in genes if g["eligible"]]
    flagged = [g for g in elig if g["flag"]]
    frac = len(flagged) / len(elig) if elig else 0.0
    label = "Typical" if frac <= 0.2 else ("Somewhat distinctive" if frac <= 0.4 else "Highly distinctive")
    distinct = sorted(flagged, key=lambda g: -g["score"])[:4]
    persona = STRATEGIES[name][pred]
    code = "DNA-" + hashlib.sha1(json.dumps({k: str(v) for k, v in row.items()}, sort_keys=True).encode()).hexdigest()[:8].upper()
    return {
        "code": code, "genes": genes,
        "persona": {"title": PERSONA.get(name, {}).get(pred, persona["title"]), "summary": persona["summary"], "segment": pred},
        "uniqueness": {"label": label, "flagged": len(flagged), "of": len(elig), "fraction": frac,
                       "distinctive": [f"{g['label']} = {g['value']} ({g['detail']})" for g in distinct]},
    }
