# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import pandas as pd

DATA_FILE = Path("data/raw/ChargePoint Data CY20Q4.csv")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading dataset...")
df = pd.read_csv(DATA_FILE, low_memory=False)

# Convert session durations into minutes
df["Total_Minutes"] = (
    pd.to_timedelta(df["Total Duration (hh:mm:ss)"], errors="coerce")
    .dt.total_seconds() / 60
)

df["Charging_Minutes"] = (
    pd.to_timedelta(df["Charging Time (hh:mm:ss)"], errors="coerce")
    .dt.total_seconds() / 60
)

# Calculate time connected after charging
df["Idle_Minutes"] = df["Total_Minutes"] - df["Charging_Minutes"]

print("\n========== IDLE TIME QUALITY CHECK ==========")
print("Missing idle values:", df["Idle_Minutes"].isna().sum())
print("Negative idle values:", (df["Idle_Minutes"] < 0).sum())
print("Zero idle values:", (df["Idle_Minutes"] == 0).sum())

valid_idle = df.loc[df["Idle_Minutes"] >= 0, "Idle_Minutes"]

print("\n========== IDLE TIME SUMMARY ==========")
print(valid_idle.describe(
    percentiles=[0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
).round(2).to_string())

# Compare possible project-defined thresholds
thresholds = [15, 30, 45, 60, 90, 120]

results = []
for threshold in thresholds:
    overstay_count = (valid_idle > threshold).sum()
    results.append({
        "Threshold_Minutes": threshold,
        "Overstay_Count": overstay_count,
        "Not_Overstay_Count": len(valid_idle) - overstay_count,
        "Overstay_Percentage": round(
            overstay_count / len(valid_idle) * 100, 2
        )
    })

threshold_report = pd.DataFrame(results)
print("\n========== POSSIBLE OVERSTAY THRESHOLDS ==========")
print(threshold_report.to_string(index=False))
threshold_report.to_csv(
    REPORT_DIR / "overstay_threshold_comparison.csv", index=False
)

# Save records with calculated targets for further processing
df.to_csv(
    "data/processed/charging_sessions_with_idle_time.csv",
    index=False
)

print("\nSaved:")
print("- reports/overstay_threshold_comparison.csv")
print("- data/processed/charging_sessions_with_idle_time.csv")
print("\nIdle-time analysis completed.")
