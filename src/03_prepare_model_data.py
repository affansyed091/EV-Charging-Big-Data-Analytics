# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import pandas as pd

DATA_FILE = Path("data/raw/ChargePoint Data CY20Q4.csv")
OUTPUT_DIR = Path("data/processed")
REPORT_DIR = Path("reports")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

OVERSTAY_THRESHOLD = 30  # Project-defined threshold in minutes

print("Loading original dataset...")
df = pd.read_csv(DATA_FILE, low_memory=False)

original_rows = len(df)
print("Original records:", original_rows)

# Remove exact duplicate records
duplicate_count = df.duplicated().sum()
df = df.drop_duplicates().copy()
print("Exact duplicates removed:", duplicate_count)

# Convert duration columns into minutes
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

# Calculate idle time
df["Idle_Minutes"] = df["Total_Minutes"] - df["Charging_Minutes"]

# Parse start date
df["Start_Date_Parsed"] = pd.to_datetime(
    df["Start Date"], errors="coerce"
)

# Remove invalid dates, durations, and negative idle times
before_cleaning = len(df)

df = df.dropna(
    subset=["Start_Date_Parsed", "Total_Minutes",
            "Charging_Minutes", "Idle_Minutes"]
).copy()

negative_count = (df["Idle_Minutes"] < 0).sum()
df = df[df["Idle_Minutes"] >= 0].copy()

print("Rows removed during cleaning:", before_cleaning - len(df))
print("Negative idle records removed:", negative_count)

# Create time-based features
df["Start_Hour"] = df["Start_Date_Parsed"].dt.hour
df["Day_of_Week"] = df["Start_Date_Parsed"].dt.dayofweek
df["Month"] = df["Start_Date_Parsed"].dt.month
df["Is_Weekend"] = (
    df["Start_Date_Parsed"].dt.dayofweek >= 5
).astype(int)

# Create project-defined classification target
df["Overstay"] = (
    df["Idle_Minutes"] > OVERSTAY_THRESHOLD
).astype(int)

# Select useful features and targets
# Identifiers and personal information are deliberately excluded.
model_columns = [
    "Station Name",
    "Port Type",
    "Plug Type",
    "Charging_Minutes",
    "Energy (kWh)",
    "Fee",
    "Start_Hour",
    "Day_of_Week",
    "Month",
    "Is_Weekend",
    "Idle_Minutes",
    "Overstay"
]

model_df = df[model_columns].copy()

# Remove rows missing essential modelling fields
model_df = model_df.dropna(
    subset=["Station Name", "Port Type", "Plug Type",
    "Charging_Minutes",
            "Energy (kWh)", "Fee", "Idle_Minutes"]
).copy()

# Save prepared dataset
output_file = OUTPUT_DIR / "ev_charging_model_data.csv"
model_df.to_csv(output_file, index=False)

# Save target distribution
target_counts = model_df["Overstay"].value_counts().sort_index()

target_report = pd.DataFrame({
    "Class": ["Not Overstay", "Overstay"],
    "Label": [0, 1],
    "Count": [
        int(target_counts.get(0, 0)),
        int(target_counts.get(1, 0))
    ]
})

target_report["Percentage"] = (
    target_report["Count"] / len(model_df) * 100
).round(2)

target_report.to_csv(
    REPORT_DIR / "overstay_class_distribution.csv", index=False
)

# Save preparation summary
with open(REPORT_DIR / "preparation_summary.txt", "w") as f:
    f.write(f"Original rows: {original_rows}\n")
    f.write(f"Duplicates removed: {duplicate_count}\n")
    f.write(f"Final modelling rows: {len(model_df)}\n")
    f.write(f"Overstay threshold: {OVERSTAY_THRESHOLD} minutes\n")
    f.write(f"Negative idle records excluded: {negative_count}\n")
    f.write("\nTarget distribution:\n")
    f.write(target_report.to_string(index=False))

print("\n========== FINAL MODELLING DATASET ==========")
print("Final records:", len(model_df))
print("Features and targets:", len(model_df.columns))
print("\nOverstay distribution:")
print(target_report.to_string(index=False))

print("\nIdle-time target summary:")
print(model_df["Idle_Minutes"].describe().round(2).to_string())

print("\nSaved modelling dataset:")
print(output_file)
print("\nSaved reports:")
print("reports/overstay_class_distribution.csv")
print("reports/preparation_summary.txt")
print("\nData preparation completed.")
