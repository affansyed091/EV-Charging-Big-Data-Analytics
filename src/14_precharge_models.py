# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import joblib

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression, ElasticNet
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix,
    mean_absolute_error, mean_squared_error, r2_score
)

warnings.filterwarnings("ignore", category=FutureWarning)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/ChargePoint Data CY20Q4.csv"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

REPORTS.mkdir(exist_ok=True)
MODELS.mkdir(exist_ok=True)

print("Loading original EV charging dataset...")
df = pd.read_csv(DATA, low_memory=False)

required = [
    "Start Date", "Total Duration (hh:mm:ss)",
    "Charging Time (hh:mm:ss)", "Station Name",
    "Model Number", "Port Number", "User ID"
]

missing = [col for col in required if col not in df.columns]
if missing:
    raise ValueError(f"Required columns missing: {missing}")

# Remove exact duplicate source records.
df = df.drop_duplicates().copy()

# Parse session start time.
df["Start Date"] = pd.to_datetime(
    df["Start Date"], errors="coerce"
)

# Convert duration strings to minutes.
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

# Target: idle time after charging.
df["Idle_Minutes"] = (
    df["Total_Minutes"] - df["Charging_Minutes"]
)

# Proposal rule: negative idle values are set to zero.
df["Idle_Minutes"] = df["Idle_Minutes"].clip(lower=0)

# Keep records with valid start time and target.
df = df.dropna(
    subset=["Start Date", "Total_Minutes",
            "Charging_Minutes", "Idle_Minutes"]
).copy()

# Target classification: more than 30 idle minutes.
df["Overstay"] = (
    df["Idle_Minutes"] > 30
).astype(int)

# Features known at plug-in time.
df["Start_Hour"] = df["Start Date"].dt.hour
df["Day_of_Week"] = df["Start Date"].dt.dayofweek
df["Month"] = df["Start Date"].dt.month
df["Is_Weekend"] = (
    df["Day_of_Week"] >= 5
).astype(int)

# -----------------------------------------------------
# HISTORICAL DRIVER FEATURES
# Only sessions at strictly earlier timestamps count.
# Missing User IDs receive zero history.
# -----------------------------------------------------

print("Calculating historical driver behaviour...")

df = df.sort_values("Start Date", kind="stable").reset_index(drop=True)

valid_users = df["User ID"].notna()

history = (
    df.loc[valid_users]
    .groupby(["User ID", "Start Date"], as_index=False)
    .agg(
        Current_Idle_Sum=("Idle_Minutes", "sum"),
        Current_Overstay_Sum=("Overstay", "sum"),
        Current_Session_Count=("Overstay", "size")
    )
    .sort_values(["User ID", "Start Date"], kind="stable")
)

grouped = history.groupby("User ID", sort=False)

history["Past_Idle_Sum"] = (
    grouped["Current_Idle_Sum"].cumsum()
    - history["Current_Idle_Sum"]
)
history["Past_Overstay_Sum"] = (
    grouped["Current_Overstay_Sum"].cumsum()
    - history["Current_Overstay_Sum"]
)
history["Past_Session_Count"] = (
    grouped["Current_Session_Count"].cumsum()
    - history["Current_Session_Count"]
)

history["Past_Average_Idle"] = np.where(
    history["Past_Session_Count"] > 0,
    history["Past_Idle_Sum"] / history["Past_Session_Count"],
    0
)

history["Past_Overstay_Rate"] = np.where(
    history["Past_Session_Count"] > 0,
    history["Past_Overstay_Sum"] / history["Past_Session_Count"],
    0
)

history_features = history[
    [
        "User ID", "Start Date", "Past_Session_Count",
        "Past_Average_Idle", "Past_Overstay_Rate"
    ]
]

df = df.merge(
    history_features,
    on=["User ID", "Start Date"],
    how="left",
    sort=False
)

history_cols = [
    "Past_Session_Count",
    "Past_Average_Idle",
    "Past_Overstay_Rate"
]
df[history_cols] = df[history_cols].fillna(0)

# Do not use User ID itself as a model feature.
categorical = [
    "Station Name",
    "Model Number",
    "Port Number"
]

numeric = [
    "Start_Hour",
    "Day_of_Week",
    "Month",
    "Is_Weekend",
    "Past_Session_Count",
    "Past_Average_Idle",
    "Past_Overstay_Rate"
]

features = categorical + numeric

for col in categorical:
    df[col] = df[col].replace("", np.nan)

for col in numeric:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.reset_index(drop=True)

print("\n========== DATA SUMMARY ==========")
print("Usable sessions:", len(df))
print("Overstay sessions:", int(df["Overstay"].sum()))
print("Overstay rate:", round(df["Overstay"].mean() * 100, 2), "%")
print("Features:", features)
print("Missing User ID sessions:", int((~valid_users).sum()))

# -----------------------------------------------------
# PREPROCESSING
# -----------------------------------------------------

def make_preprocessor():
    return ColumnTransformer([
        ("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore"))
        ]), categorical),

        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ]), numeric)
    ])

def make_classifiers():
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            random_state=7
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=100,
            max_depth=5,
            class_weight="balanced",
            random_state=7,
            n_jobs=-1
        )
    }

def evaluate_classification(train, test, label):
    X_train, X_test = train[features], test[features]
    y_train, y_test = train["Overstay"], test["Overstay"]

    results = []
    details = []

    for name, model in make_classifiers().items():
        pipeline = Pipeline([
            ("preprocessor", make_preprocessor()),
            ("model", model)
        ])

        print(f"Training {name} — {label}...")
        pipeline.fit(X_train, y_train)

        predictions = pipeline.predict(X_test)
        probabilities = pipeline.predict_proba(X_test)[:, 1]
        matrix = confusion_matrix(y_test, predictions, labels=[0, 1])

        results.append({
            "Evaluation": label,
            "Model": name,
            "Training_Rows": len(train),
            "Testing_Rows": len(test),
            "Accuracy": accuracy_score(y_test, predictions),
            "Precision": precision_score(y_test, predictions, zero_division=0),
            "Recall": recall_score(y_test, predictions, zero_division=0),
            "F1": f1_score(y_test, predictions, zero_division=0),
            "ROC_AUC": (
                roc_auc_score(y_test, probabilities)
                if y_test.nunique() == 2 else np.nan
            )
        })

        details.append({
            "Evaluation": label,
            "Model": name,
            "TN": matrix[0, 0],
            "FP": matrix[0, 1],
            "FN": matrix[1, 0],
            "TP": matrix[1, 1]
        })

        if label == "Random 80-20":
            filename = name.lower().replace(" ", "_")
            joblib.dump(
                pipeline,
                MODELS / f"precharge_{filename}.joblib"
            )

    return results, details

def evaluate_regression(train, test, label):
    X_train, X_test = train[features], test[features]
    y_train = train["Idle_Minutes"]
    y_test = test["Idle_Minutes"]

    # Winsorize training targets at the training 99th percentile.
    # Test targets remain unchanged for honest evaluation.
    upper_limit = y_train.quantile(0.99)
    y_train_capped = y_train.clip(upper=upper_limit)

    pipeline = Pipeline([
        ("preprocessor", make_preprocessor()),
        ("model", ElasticNet(
            alpha=0.1,
            l1_ratio=0.5,
            max_iter=10000,
            random_state=7
        ))
    ])

    print(f"Training Elastic Net — {label}...")
    pipeline.fit(X_train, y_train_capped)
    predictions = pipeline.predict(X_test)

    result = {
        "Evaluation": label,
        "Model": "Elastic Net Regression",
        "Training_Rows": len(train),
        "Testing_Rows": len(test),
        "Training_Target_99th_Percentile": upper_limit,
        "MAE_Minutes": mean_absolute_error(y_test, predictions),
        "RMSE_Minutes": np.sqrt(mean_squared_error(y_test, predictions)),
        "R2": r2_score(y_test, predictions),
        "Negative_Predictions": int((predictions < 0).sum())
    }

    if label == "Random 80-20":
        joblib.dump(
            pipeline,
            MODELS / "precharge_elastic_net.joblib"
        )

    return result

# -----------------------------------------------------
# EVALUATION 1: RANDOM 80/20 SPLIT, SEED 7
# -----------------------------------------------------

train_random, test_random = train_test_split(
    df,
    test_size=0.20,
    random_state=7,
    stratify=df["Overstay"]
)

random_class, random_details = evaluate_classification(
    train_random, test_random, "Random 80-20"
)

random_reg = evaluate_regression(
    train_random, test_random, "Random 80-20"
)

# -----------------------------------------------------
# EVALUATION 2: CHRONOLOGICAL HOLDOUT
# Train through 2019; test on 2020.
# -----------------------------------------------------

train_time = df[df["Start Date"].dt.year <= 2019].copy()
test_time = df[df["Start Date"].dt.year == 2020].copy()

if train_time.empty or test_time.empty:
    raise ValueError("Chronological training or test data is empty.")

time_class, time_details = evaluate_classification(
    train_time, test_time, "Train 2011-2019 / Test 2020"
)

time_reg = evaluate_regression(
    train_time, test_time, "Train 2011-2019 / Test 2020"
)

# -----------------------------------------------------
# SAVE RESULTS
# -----------------------------------------------------

pd.DataFrame(random_class + time_class).to_csv(
    REPORTS / "precharge_classification_results.csv",
    index=False
)

pd.DataFrame(random_details + time_details).to_csv(
    REPORTS / "precharge_confusion_matrices.csv",
    index=False
)

pd.DataFrame([random_reg, time_reg]).to_csv(
    REPORTS / "precharge_regression_results.csv",
    index=False
)

print("\n========== PRE-CHARGE CLASSIFICATION RESULTS ==========")
print(pd.DataFrame(random_class + time_class).to_string(index=False))

print("\n========== PRE-CHARGE REGRESSION RESULTS ==========")
print(pd.DataFrame([random_reg, time_reg]).to_string(index=False))

print("\nSaved reports:")
print("reports/precharge_classification_results.csv")
print("reports/precharge_confusion_matrices.csv")
print("reports/precharge_regression_results.csv")

print("\nSaved models:")
print("models/precharge_logistic_regression.joblib")
print("models/precharge_random_forest.joblib")
print("models/precharge_elastic_net.joblib")

print("\nPre-charge modelling completed.")
