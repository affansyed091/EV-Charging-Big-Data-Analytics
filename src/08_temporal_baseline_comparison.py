# Instructor Part Code: PENDING — replace when assigned.

import pandas as pd
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, balanced_accuracy_score
)

Path("reports").mkdir(exist_ok=True)

print("Loading dataset...")

df = pd.read_csv(
    "data/raw/ChargePoint Data CY20Q4.csv",
    low_memory=False
)

df = df.drop_duplicates().copy()

df["Start Date"] = pd.to_datetime(
    df["Start Date"], errors="coerce"
)

df["Total_Minutes"] = (
    pd.to_timedelta(
        df["Total Duration (hh:mm:ss)"], errors="coerce"
    ).dt.total_seconds() / 60
)

df["Charging_Minutes"] = (
    pd.to_timedelta(
        df["Charging Time (hh:mm:ss)"], errors="coerce"
    ).dt.total_seconds() / 60
)

df["Idle_Minutes"] = (
    df["Total_Minutes"] - df["Charging_Minutes"]
)

df = df.dropna(subset=[
    "Start Date", "Total_Minutes",
    "Charging_Minutes", "Idle_Minutes"
])

df = df[df["Idle_Minutes"] >= 0].copy()

df["Start_Hour"] = df["Start Date"].dt.hour
df["Day_of_Week"] = df["Start Date"].dt.dayofweek
df["Month"] = df["Start Date"].dt.month
df["Is_Weekend"] = (
    df["Day_of_Week"] >= 5
).astype(int)

df["Overstay"] = (
    df["Idle_Minutes"] > 30
).astype(int)

for col in ["Energy (kWh)", "Fee"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

train = df[df["Start Date"].dt.year <= 2019].copy()
test = df[df["Start Date"].dt.year == 2020].copy()

categorical = ["Station Name", "Port Type", "Plug Type"]

numeric_all = [
    "Charging_Minutes", "Energy (kWh)", "Fee",
    "Start_Hour", "Day_of_Week", "Month", "Is_Weekend"
]

print("\n========== CLASS DISTRIBUTION ==========")

positive_rate = test["Overstay"].mean()
majority_class = int(train["Overstay"].mode()[0])

print("2020 test rows:", len(test))
print("2020 overstay cases:", int(test["Overstay"].sum()))
print("2020 non-overstay cases:", int((test["Overstay"] == 0).sum()))
print("2020 overstay percentage:", round(positive_rate * 100, 2))
print("Majority class in training:", majority_class)

X_test_all = test[categorical + numeric_all]
y_test = test["Overstay"]

results = []

# Majority-class baseline
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(train[categorical + numeric_all], train["Overstay"])

baseline_predictions = baseline.predict(
    test[categorical + numeric_all]
)

results.append({
    "Experiment": "Majority baseline",
    "Accuracy": accuracy_score(y_test, baseline_predictions),
    "Balanced_Accuracy": balanced_accuracy_score(
        y_test, baseline_predictions
    ),
    "Precision": precision_score(
        y_test, baseline_predictions, zero_division=0
    ),
    "Recall": recall_score(
        y_test, baseline_predictions, zero_division=0
    ),
    "F1": f1_score(
        y_test, baseline_predictions, zero_division=0
    ),
    "ROC_AUC": None
})

# Random Forest experiments
experiments = {
    "Random Forest - all features": numeric_all,
    "Random Forest - without Fee": [
        col for col in numeric_all if col != "Fee"
    ]
}

for experiment_name, numeric_features in experiments.items():

    features = categorical + numeric_features

    preprocessing = ColumnTransformer([
        ("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore"))
        ]), categorical),

        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ]), numeric_features)
    ])

    model = Pipeline([
        ("preprocessor", preprocessing),
        ("classifier", RandomForestClassifier(
            n_estimators=200,
            max_depth=20,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1
        ))
    ])

    print("\nTraining:", experiment_name)

    model.fit(train[features], train["Overstay"])

    predictions = model.predict(X_test_all[features])
    probabilities = model.predict_proba(X_test_all[features])[:, 1]

    results.append({
        "Experiment": experiment_name,
        "Accuracy": accuracy_score(y_test, predictions),
        "Balanced_Accuracy": balanced_accuracy_score(
            y_test, predictions
        ),
        "Precision": precision_score(
            y_test, predictions, zero_division=0
        ),
        "Recall": recall_score(
            y_test, predictions, zero_division=0
        ),
        "F1": f1_score(
            y_test, predictions, zero_division=0
        ),
        "ROC_AUC": roc_auc_score(y_test, probabilities)
    })

results_df = pd.DataFrame(results)

print("\n========== TEMPORAL MODEL COMPARISON ==========")
print(results_df.to_string(index=False))

results_df.to_csv(
    "reports/temporal_baseline_comparison.csv",
    index=False
)

print("\nSaved: reports/temporal_baseline_comparison.csv")
print("Comparison completed.")
