"""
Creates customer_intelligence/outputs/<name>/test_scores.csv for the Profit calculator.

Why: the saved model.joblib files were trained on ALL customers, so they cannot be used to measure
anything. This script repeats the exact train/test split of train.py, fits the SAME winning model on
the training part only, and scores the unseen test customers (columns: y_true, score).
It also checks that the test accuracy matches outputs/<name>/metrics.json.

    python make_test_scores.py                  # every missing file, for the four two-class models
    python make_test_scores.py suv telecom      # only these
    python make_test_scores.py --force          # recompute even if the file exists
"""
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "customer_intelligence")
os.chdir(ROOT)                      # datasets.load() reads data/<name>.csv relative to this folder
sys.path.insert(0, ROOT)

from sklearn.compose import ColumnTransformer, make_column_selector as sel  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold, train_test_split  # noqa: E402
from sklearn.neural_network import MLPClassifier  # noqa: E402
from sklearn.pipeline import Pipeline, make_pipeline  # noqa: E402
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler  # noqa: E402

from datasets import DATASETS, load  # noqa: E402

SEED = 42
TWO_CLASS = ["suv", "auto_insurance", "vehicle_insurance", "telecom"]


def model_for(name):
    """Same settings as MODELS in train.py (only the winners of the four two-class datasets)."""
    if name == "CatBoost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(iterations=600, learning_rate=0.02, depth=5, l2_leaf_reg=5,
                                  random_seed=SEED, verbose=0)
    return {
        "Neural Net": lambda: MLPClassifier((32,), alpha=1.0, max_iter=1500, random_state=SEED),
        "Logistic Regression": lambda: LogisticRegression(C=0.5, max_iter=3000),
        "HistGradientBoosting": lambda: HistGradientBoostingClassifier(
            learning_rate=0.03, max_iter=150, max_leaf_nodes=15, random_state=SEED),
    }[name]()


def prep():
    return ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), sel(dtype_include=np.number)),
        ("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="Missing"),
                              OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
         sel(dtype_exclude=np.number))])


def split_indexes(name, X, y):
    """Identical to train.py: repeated customers never sit on both sides of the split."""
    cfg = DATASETS[name]
    if "group" in cfg:
        groups = X.groupby(cfg["group"], dropna=False).ngroup().values
        return next(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(X, y, groups))
    return train_test_split(np.arange(len(X)), test_size=0.2, stratify=y, random_state=SEED)


def make(name):
    metrics = json.load(open(f"outputs/{name}/metrics.json"))
    df, X, y, classes = load(name)
    train, test = split_indexes(name, X, y)
    pipe = Pipeline([("fe", FunctionTransformer(DATASETS[name]["features"])), ("prep", prep()),
                     ("model", model_for(metrics["best_model"]))]).fit(X.iloc[train], y[train])
    score = pipe.predict_proba(X.iloc[test])[:, 1]
    thr = metrics.get("threshold")
    pred = (score >= thr).astype(int) if thr is not None else (score >= 0.5).astype(int)
    acc = float((pred == y[test]).mean())
    pd.DataFrame({"y_true": y[test], "score": np.round(score, 6)}).to_csv(f"outputs/{name}/test_scores.csv", index=False)
    json.dump({"n_test": int(len(test)), "positives": int(y[test].sum()), "accuracy": acc,
               "reported_accuracy": metrics["accuracy"], "model": metrics["best_model"]},
              open(f"outputs/{name}/test_scores.json", "w"), indent=1)
    ok = abs(acc - metrics["accuracy"]) < 0.0015
    print(f"  {name}: {len(test):,} test customers, accuracy {acc:.4f} vs reported {metrics['accuracy']:.4f}"
          f" -> {'MATCH' if ok else 'DIFFERENT (check package versions!)'}")
    return ok


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    names = args or TWO_CLASS
    all_ok = True
    for n in names:
        if n not in TWO_CLASS:
            print(f"  {n}: skipped (only {', '.join(TWO_CLASS)} have a Profit calculator)"); continue
        if os.path.exists(f"outputs/{n}/test_scores.csv") and not force:
            print(f"  {n}: already done"); continue
        print(f"  {n}: working ...", flush=True)
        try:
            all_ok &= make(n)
        except ModuleNotFoundError as e:
            print(f"  {n}: needs the package '{e.name}'  ->  pip install -r requirements.txt"); all_ok = False
    sys.exit(0 if all_ok else 1)
