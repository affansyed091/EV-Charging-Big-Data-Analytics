# Instructor Part Code: PENDING — replace when assigned.

import pandas as pd
from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, mean_absolute_error, r2_score
)
from sklearn.linear_model import LinearRegression

df = pd.read_csv("data/processed/ev_charging_model_data.csv")

categorical = ["Station Name", "Port Type", "Plug Type"]
numeric = [
    "Charging_Minutes", "Energy (kWh)", "Fee",
    "Start_Hour", "Day_of_Week", "Month", "Is_Weekend"
]

X = df[categorical + numeric]
y = df["Overstay"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

results = []

for experiment in ["All features", "Without Fee"]:
    selected_numeric = numeric.copy()

    if experiment == "Without Fee":
        selected_numeric.remove("Fee")

    selected_features = categorical + selected_numeric

    preprocessing = ColumnTransformer([
        ("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore"))
        ]), categorical),
        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ]), selected_numeric)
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

    model.fit(X_train[selected_features], y_train)

    predictions = model.predict(X_test[selected_features])
    probabilities = model.predict_proba(X_test[selected_features])[:, 1]

    results.append({
        "Experiment": experiment,
        "Accuracy": accuracy_score(y_test, predictions),
        "Precision": precision_score(y_test, predictions),
        "Recall": recall_score(y_test, predictions),
        "F1": f1_score(y_test, predictions),
        "ROC_AUC": roc_auc_score(y_test, probabilities)
    })

    print("\nCompleted:", experiment)

# Regression feature sensitivity
regression_results = []

for experiment in ["All features", "Without Fee"]:
    selected_numeric = numeric.copy()

    if experiment == "Without Fee":
        selected_numeric.remove("Fee")

    selected_features = categorical + selected_numeric

    X_train_r, X_test_r, y_train_r, y_test_r = train_test_split(
        df[selected_features],
        df["Idle_Minutes"],
        test_size=0.20,
        random_state=42
    )

    preprocessing = ColumnTransformer([
        ("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore"))
        ]), categorical),
        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ]), selected_numeric)
    ])

    model = Pipeline([
        ("preprocessor", preprocessing),
        ("regressor", LinearRegression())
    ])

    model.fit(X_train_r, y_train_r)
    predictions = model.predict(X_test_r)

    regression_results.append({
        "Experiment": experiment,
        "MAE": mean_absolute_error(y_test_r, predictions),
        "R2": r2_score(y_test_r, predictions)
    })

print("\n========== CLASSIFICATION FEATURE COMPARISON ==========")
classification_df = pd.DataFrame(results)
print(classification_df.to_string(index=False))
classification_df.to_csv(
    "reports/feature_validation_classification.csv", index=False
)

print("\n========== REGRESSION FEATURE COMPARISON ==========")
regression_df = pd.DataFrame(regression_results)
print(regression_df.to_string(index=False))
regression_df.to_csv(
    "reports/feature_validation_regression.csv", index=False
)

print("\nFeature validation completed.")
