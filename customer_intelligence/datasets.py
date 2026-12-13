"""Everything that differs between the three customer datasets lives here."""
import numpy as np
import pandas as pd


def auto_features(df):
    X = df.copy()
    X["n_missing"] = df.isna().sum(axis=1)
    X["Spending_Ord"] = X.Spending_Score.map({"Low": 0, "Average": 1, "High": 2})
    X["Age_per_Family"] = X.Age / X.Family_Size
    X["Exp_per_Age"] = X.Work_Experience / X.Age
    X["Prof_Spend"] = X.Profession.fillna("Missing") + "_" + X.Spending_Score
    return X




def wholesale_features(df):
    spend = [c for c in df.columns if c != "Region"]
    X = np.log1p(df[spend])
    total = df[spend].sum(axis=1)
    X["log_total"] = np.log1p(total)
    for c in spend:
        X[c + "_share"] = df[c] / total
    X["Region"] = df.Region.astype(str)
    return X


def telecom_features(df):
    X = df.copy()
    X["TotalCharges"] = pd.to_numeric(X.TotalCharges, errors="coerce")
    X["avg_monthly"] = X.TotalCharges / X.tenure.clip(lower=1)
    X["n_services"] = (df == "Yes").sum(axis=1)
    X["SeniorCitizen"] = X.SeniorCitizen.astype(str)
    return X


def suv_features(df):
    X = df.copy()
    X["salary_per_age"] = X.EstimatedSalary / X.Age
    return X


def auto_insurance_features(df):
    X = df.drop(columns=["Effective To Date"])
    X["claim_per_premium"] = X["Total Claim Amount"] / X["Monthly Premium Auto"]
    return X


def vehicle_features(df):
    X = df.copy()
    for c in ["Region_Code", "Policy_Sales_Channel", "Driving_License", "Previously_Insured"]:
        X[c] = X[c].astype(str)
    return X


DATASETS = {
    "automobile": dict(target="Segmentation", labels={"A": "A", "B": "B", "C": "C", "D": "D"},
                       drop=["ID"], features=auto_features, repeats=1),
    "wholesale": dict(target="Channel", labels={1: "Horeca", 2: "Retail"},
                      drop=[], features=wholesale_features, repeats=5),
    "telecom": dict(target="Churn", labels={"No": "Loyal", "Yes": "Churn"},
                    drop=["customerID"], features=telecom_features, repeats=1),
    # automotive
    "suv": dict(target="Purchased", labels={0: "No purchase", 1: "Buys SUV"}, drop=["User ID"],
                features=suv_features, repeats=5, group=["Gender", "Age", "EstimatedSalary"]),
    "auto_insurance": dict(target="Response", labels={"No": "No response", "Yes": "Responds"}, drop=["Customer"],
                           features=auto_insurance_features, repeats=1, imbalanced=True,
                           # repeated records share these values: keep them on one side of every split
                           group=["Customer Lifetime Value", "Income", "Monthly Premium Auto", "Total Claim Amount"]),
    "vehicle_insurance": dict(target="Response", labels={0: "Not interested", 1: "Interested"}, drop=["id"],
                              features=vehicle_features, repeats=1, imbalanced=True, compare_rows=30000,
                              group=["Gender", "Age", "Driving_License", "Region_Code", "Previously_Insured",
                                     "Vehicle_Age", "Vehicle_Damage", "Annual_Premium", "Policy_Sales_Channel", "Vintage"]),
    # no labels: pattern discovery by clustering
    "mall": dict(task="cluster", drop=["CustomerID"],
                 columns=["Age", "Annual Income (k$)", "Spending Score (1-100)"]),
}


def load(name):
    cfg = DATASETS[name]
    df = pd.read_csv(f"data/{name}.csv")
    classes = list(cfg["labels"].values())
    y = df[cfg["target"]].map(cfg["labels"]).map(classes.index).values
    X = df.drop(columns=cfg["drop"] + [cfg["target"]])
    return df, X, y, classes
