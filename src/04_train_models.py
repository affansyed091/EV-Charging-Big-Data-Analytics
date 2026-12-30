# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import pandas as pd
import numpy as np
import joblib

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix,
    mean_absolute_error, mean_squared_error, r2_score
)

DATA_FILE = Path("data/processed/ev_charging_model_data.csv")
MODEL_DIR = Path("models")
REPORT_DIR = Path("reports")

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading prepared dataset...")
df = pd.read_csv(DATA_FILE)

# Features available for modelling
categorical_features = [
    "Station Name",
    "Port Type",
    "Plug Type"
]

numeric_features = [
    "Charging_Minutes",
    "Energy (kWh)",
    "Fee",
    "Start_Hour",
    "Day_of_Week",
    "Month",
    "Is_Weekend"
]

features = categorical_features + numeric_features

# Preprocessing for categorical and numerical columns
preprocessor = ColumnTransformer(
    transformers=[
        (
            "categorical",
            Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore"))
            ]),
            categorical_features
        ),
        (
            "numeric",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler())
            ]),
            numeric_features
        )
    ]
)

# =====================================================
# PART A: CLASSIFICATION
# =====================================================

print("\n========== CLASSIFICATION MODELS ==========")

X = df[features]
y = df["Overstay"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

print("Classification training records:", len(X_train))
print("Classification testing records:", len(X_test))

classifiers = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ),
    "Random Forest": RandomForestClassifier(
        n_estimators=200,
        max_depth=20,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1
    )
}

classification_results = []
classification_details = []

for name, classifier in classifiers.items():
    print(f"\nTraining {name}...")

    pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("model", classifier)
    ])

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_test)
    probabilities = pipeline.predict_proba(X_test)[:, 1]

    accuracy = accuracy_score(y_test, predictions)
    precision = precision_score(y_test, predictions, zero_division=0)
    recall = recall_score(y_test, predictions, zero_division=0)
    f1 = f1_score(y_test, predictions, zero_division=0)
    auc = roc_auc_score(y_test, probabilities)

    classification_results.append({
        "Model": name,
        "Accuracy": accuracy,
        "Precision": precision,
        "Recall": recall,
        "F1_Score": f1,
        "ROC_AUC": auc
    })

    matrix = confusion_matrix(y_test, predictions)

    classification_details.append({
        "Model": name,
        "True_Negatives": int(matrix[0, 0]),
        "False_Positives": int(matrix[0, 1]),
        "False_Negatives": int(matrix[1, 0]),
        "True_Positives": int(matrix[1, 1])
    })

    filename = name.lower().replace(" ", "_")
    joblib.dump(pipeline, MODEL_DIR / f"{filename}.joblib")

    print("Accuracy:", round(accuracy, 4))
    print("Precision:", round(precision, 4))
    print("Recall:", round(recall, 4))
    print("F1-score:", round(f1, 4))
    print("ROC-AUC:", round(auc, 4))

classification_report = pd.DataFrame(classification_results)
classification_report.to_csv(
    REPORT_DIR / "classification_model_comparison.csv",
    index=False
)

pd.DataFrame(classification_details).to_csv(
    REPORT_DIR / "classification_confusion_matrices.csv",
    index=False
)

# =====================================================
# PART B: REGRESSION
# =====================================================

print("\n========== LINEAR REGRESSION ==========")

X_reg = df[features]
y_reg = df["Idle_Minutes"]

X_train_reg, X_test_reg, y_train_reg, y_test_reg = train_test_split(
    X_reg, y_reg,
    test_size=0.20,
    random_state=42
)

regression_pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("model", LinearRegression())
])

print("Training Linear Regression...")
regression_pipeline.fit(X_train_reg, y_train_reg)

reg_predictions = regression_pipeline.predict(X_test_reg)

mae = mean_absolute_error(y_test_reg, reg_predictions)
rmse = np.sqrt(mean_squared_error(y_test_reg, reg_predictions))
r2 = r2_score(y_test_reg, reg_predictions)

regression_results = pd.DataFrame([{
    "Model": "Linear Regression",
    "MAE_Minutes": mae,
    "RMSE_Minutes": rmse,
    "R2_Score": r2
}])

regression_results.to_csv(
    REPORT_DIR / "regression_model_results.csv",
    index=False
)

joblib.dump(
    regression_pipeline,
    MODEL_DIR / "linear_regression.joblib"
)

print("MAE:", round(mae, 4), "minutes")
print("RMSE:", round(rmse, 4), "minutes")
print("R2-score:", round(r2, 4))

# Save a sample of actual and predicted values
prediction_sample = pd.DataFrame({
    "Actual_Idle_Minutes": y_test_reg.iloc[:1000].values,
    "Predicted_Idle_Minutes": reg_predictions[:1000]
})

prediction_sample.to_csv(
    REPORT_DIR / "regression_prediction_sample.csv",
    index=False
)

print("\n========== FINAL CLASSIFICATION COMPARISON ==========")
print(classification_report.to_string(index=False))

print("\n========== REGRESSION RESULTS ==========")
print(regression_results.to_string(index=False))

print("\nModels saved in models/")
print("Evaluation reports saved in reports/")
print("\nModel training completed.")
