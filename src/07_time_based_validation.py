# Instructor Part Code: PENDING — replace when assigned.

import pandas as pd
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, mean_absolute_error,
    mean_squared_error, r2_score
)

Path("reports").mkdir(exist_ok=True)

print("Loading original dataset...")
df = pd.read_csv("data/raw/ChargePoint Data CY20Q4.csv")

# Prepare target and time features
df = df.drop_duplicates().copy()
df["Start Date"] = pd.to_datetime(df["Start Date"], errors="coerce")
df["Total_Minutes"] = (
    pd.to_timedelta(df["Total Duration (hh:mm:ss)"], errors="coerce")
    .dt.total_seconds() / 60
)
df["Charging_Minutes"] = (
    pd.to_timedelta(df["Charging Time (hh:mm:ss)"], errors="coerce")
    .dt.total_seconds() / 60
)

df["Idle_Minutes"] = df["Total_Minutes"] - df["Charging_Minutes"]

df = df.dropna(subset=[
    "Start Date", "Total_Minutes",
    "Charging_Minutes", "Idle_Minutes"
])

df = df[df["Idle_Minutes"] >= 0].copy()

df["Start_Hour"] = df["Start Date"].dt.hour
df["Day_of_Week"] = df["Start Date"].dt.dayofweek
df["Month"] = df["Start Date"].dt.month
df["Is_Weekend"] = (df["Day_of_Week"] >= 5).astype(int)
df["Overstay"] = (df["Idle_Minutes"] > 30).astype(int)

# Numeric conversion
for col in ["Energy (kWh)", "Fee"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

categorical = ["Station Name", "Port Type", "Plug Type"]
numeric = [
    "Charging_Minutes", "Energy (kWh)", "Fee",
    "Start_Hour", "Day_of_Week", "Month", "Is_Weekend"
]
features = categorical + numeric

# Chronological split
train = df[df["Start Date"].dt.year <= 2019].copy()
test = df[df["Start Date"].dt.year == 2020].copy()

print("\n========== DATA SPLIT ==========")
print("Training rows (2011-2019):", len(train))
print("Testing rows (2020):", len(test))

if train.empty or test.empty:
    raise ValueError("Training or testing data is empty. Check the date column.")

X_train = train[features]
X_test = test[features]

y_train = train["Overstay"]
y_test = test["Overstay"]

preprocessing = ColumnTransformer([
    ("cat", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore"))
    ]), categorical),
    ("num", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler())
    ]), numeric)
])

# Classification
classifier = Pipeline([
    ("preprocessor", preprocessing),
    ("model", RandomForestClassifier(
        n_estimators=200,
        max_depth=20,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1
    ))
])

print("\nTraining classification model...")
classifier.fit(X_train, y_train)

class_predictions = classifier.predict(X_test)
class_probabilities = classifier.predict_proba(X_test)[:, 1]

classification_results = {
    "Training_Period": "2011-2019",
    "Testing_Period": "2020",
    "Training_Rows": len(train),
    "Testing_Rows": len(test),
    "Accuracy": accuracy_score(y_test, class_predictions),
    "Precision": precision_score(y_test, class_predictions, zero_division=0),
    "Recall": recall_score(y_test, class_predictions, zero_division=0),
    "F1": f1_score(y_test, class_predictions, zero_division=0),
    "ROC_AUC": roc_auc_score(y_test, class_probabilities)
}

# Regression
print("\nTraining regression model...")
regression = Pipeline([
    ("preprocessor", preprocessing),
    ("model", LinearRegression())
])

regression.fit(X_train, train["Idle_Minutes"])
reg_predictions = regression.predict(X_test)

regression_results = {
    "Training_Period": "2011-2019",
    "Testing_Period": "2020",
    "MAE": mean_absolute_error(test["Idle_Minutes"], reg_predictions),
    "RMSE": mean_squared_error(
        test["Idle_Minutes"], reg_predictions
    ) ** 0.5,
    "R2": r2_score(test["Idle_Minutes"], reg_predictions),
    "Negative_Predictions": int((reg_predictions < 0).sum())
}

print("\n========== 2020 CLASSIFICATION RESULTS ==========")
for key, value in classification_results.items():
    print(f"{key}: {value}")

print("\n========== 2020 REGRESSION RESULTS ==========")
for key, value in regression_results.items():
    print(f"{key}: {value}")

pd.DataFrame([classification_results]).to_csv(
    "reports/time_based_classification_results.csv", index=False
)
pd.DataFrame([regression_results]).to_csv(
    "reports/time_based_regression_results.csv", index=False
)

print("\nTime-based validation completed.")
print("Results saved in the reports folder.")
