# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix

DATA = Path("data/processed/ev_charging_model_data.csv")
MODEL_DIR = Path("models")
REPORT_DIR = Path("reports")
FIGURE_DIR = Path("figures")

REPORT_DIR.mkdir(exist_ok=True)
FIGURE_DIR.mkdir(exist_ok=True)

df = pd.read_csv(DATA)

categorical = ["Station Name", "Port Type", "Plug Type"]
numeric = [
    "Charging_Minutes",
    "Energy (kWh)",
    "Fee",
    "Start_Hour",
    "Day_of_Week",
    "Month",
    "Is_Weekend"
]
features = categorical + numeric

# Recreate the same classification and regression splits
X = df[features]
y = df["Overstay"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

X_reg_train, X_reg_test, y_reg_train, y_reg_test = train_test_split(
    X, df["Idle_Minutes"], test_size=0.20, random_state=42
)

# Load trained models
logistic = joblib.load(MODEL_DIR / "logistic_regression.joblib")
forest = joblib.load(MODEL_DIR / "random_forest.joblib")
linear = joblib.load(MODEL_DIR / "linear_regression.joblib")

# 1. Confusion matrices
for name, model in [
    ("Logistic Regression", logistic),
    ("Random Forest", forest)
]:
    predictions = model.predict(X_test)
    matrix = confusion_matrix(y_test, predictions)

    fig, ax = plt.subplots(figsize=(6, 5))
    display = ax.imshow(matrix)
    ax.set_title(f"{name} Confusion Matrix")
    ax.set_xlabel("Predicted class")
    ax.set_ylabel("Actual class")
    ax.set_xticks([0, 1], ["Not Overstay", "Overstay"])
    ax.set_yticks([0, 1], ["Not Overstay", "Overstay"])

    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(matrix[i, j]),
                    ha="center", va="center")

    fig.colorbar(display, ax=ax)
    fig.tight_layout()
    filename = name.lower().replace(" ", "_")
    fig.savefig(FIGURE_DIR / f"{filename}_confusion_matrix.png", dpi=150)
    plt.close(fig)

# 2. Random Forest feature importance
forest_model = forest.named_steps["model"]
preprocessor = forest.named_steps["preprocessor"]

feature_names = preprocessor.get_feature_names_out()
importance = forest_model.feature_importances_

importance_df = pd.DataFrame({
    "Feature": feature_names,
    "Importance": importance
}).sort_values("Importance", ascending=False)

importance_df.to_csv(
    REPORT_DIR / "random_forest_feature_importance.csv",
    index=False
)

top = importance_df.head(15).sort_values("Importance")

fig, ax = plt.subplots(figsize=(10, 7))
ax.barh(top["Feature"], top["Importance"])
ax.set_title("Random Forest - Top 15 Feature Importances")
ax.set_xlabel("Importance")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "random_forest_feature_importance.png", dpi=150)
plt.close(fig)

# 3. Regression predictions and residuals
actual = y_reg_test.to_numpy()
predicted = linear.predict(X_reg_test)
residuals = actual - predicted

regression_diagnostics = pd.DataFrame({
    "Actual_Idle_Minutes": actual,
    "Predicted_Idle_Minutes": predicted,
    "Residual": residuals
})

regression_diagnostics.to_csv(
    REPORT_DIR / "regression_residuals.csv",
    index=False
)

# Actual versus predicted (sample for readable plotting)
sample_size = min(3000, len(actual))
rng = np.random.default_rng(42)
indices = rng.choice(len(actual), size=sample_size, replace=False)

fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(actual[indices], predicted[indices], alpha=0.3)
ax.set_title("Linear Regression: Actual vs Predicted Idle Time")
ax.set_xlabel("Actual idle time (minutes)")
ax.set_ylabel("Predicted idle time (minutes)")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "regression_actual_vs_predicted.png", dpi=150)
plt.close(fig)

# Residual plot
fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(predicted[indices], residuals[indices], alpha=0.3)
ax.axhline(0, linestyle="--")
ax.set_title("Linear Regression Residual Plot")
ax.set_xlabel("Predicted idle time (minutes)")
ax.set_ylabel("Residual (minutes)")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "regression_residual_plot.png", dpi=150)
plt.close(fig)

# Residual summary
print("\n========== TOP 15 RANDOM FOREST FEATURES ==========")
print(importance_df.head(15).to_string(index=False))

print("\n========== REGRESSION RESIDUAL SUMMARY ==========")
print(regression_diagnostics["Residual"].describe().round(2).to_string())

print("\n========== NEGATIVE REGRESSION PREDICTIONS ==========")
print("Negative predictions:", int((predicted < 0).sum()))

print("\n========== OUTPUT FILES ==========")
print("reports/random_forest_feature_importance.csv")
print("reports/regression_residuals.csv")
print("figures/random_forest_feature_importance.png")
print("figures/logistic_regression_confusion_matrix.png")
print("figures/random_forest_confusion_matrix.png")
print("figures/regression_actual_vs_predicted.png")
print("figures/regression_residual_plot.png")

print("\nModel diagnostics completed.")
