# Instructor Part Code: PENDING — replace when assigned.

from pathlib import Path
import pandas as pd

DATA_FILE = Path("data/raw/ChargePoint Data CY20Q4.csv")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading dataset...")
df = pd.read_csv(DATA_FILE, low_memory=False)

print("\n========== DATASET OVERVIEW ==========")
print("Rows:", len(df))
print("Columns:", len(df.columns))
print("\nColumn names:")
print(df.columns.tolist())

print("\n========== FIRST FIVE ROWS ==========")
print(df.head().to_string())

print("\n========== DATA TYPES ==========")
print(df.dtypes.to_string())

print("\n========== MISSING VALUES ==========")
missing = pd.DataFrame({
    "Missing_Count": df.isna().sum(),
    "Missing_Percentage": (df.isna().mean() * 100).round(2)
})
print(missing.to_string())
missing.to_csv(REPORT_DIR / "missing_values.csv")

print("\n========== DUPLICATES ==========")
print("Duplicate rows:", df.duplicated().sum())

print("\n========== DATE ANALYSIS ==========")
for column in ["Start Date", "End Date"]:
    dates = pd.to_datetime(df[column], errors="coerce")
    print(f"\n{column}")
    print("Invalid dates:", dates.isna().sum())
    print("Earliest:", dates.min())
    print("Latest:", dates.max())

print("\n========== DURATION ANALYSIS ==========")
for column in ["Total Duration (hh:mm:ss)", "Charging Time (hh:mm:ss)"]:
    minutes = pd.to_timedelta(df[column], errors="coerce").dt.total_seconds() / 60
    print(f"\n{column}")
    print(minutes.describe().round(2).to_string())

print("\n========== NUMERIC SUMMARY ==========")
numeric_columns = ["Energy (kWh)", "Fee", "GHG Savings (kg)"]
available = [c for c in numeric_columns if c in df.columns]
print(df[available].describe().round(2).to_string())

print("\n========== CATEGORY COUNTS ==========")
category_columns = [
    "Station Name", "City", "State/Province",
    "Country", "Port Type", "Plug Type", "Ended By"
]
for column in category_columns:
    if column in df.columns:
        print(f"\n{column} — unique values: {df[column].nunique(dropna=True)}")
        print(df[column].value_counts(dropna=False).head(10).to_string())

print("\n========== YEARLY SESSION COUNTS ==========")
df["Parsed Start Date"] = pd.to_datetime(df["Start Date"], errors="coerce")
df["Year"] = df["Parsed Start Date"].dt.year
yearly = df["Year"].value_counts().sort_index()
print(yearly.to_string())
yearly.rename_axis("Year").reset_index(name="Sessions").to_csv(
    REPORT_DIR / "yearly_sessions.csv", index=False
)

print("\n========== DATA DICTIONARY ==========")
dictionary = pd.DataFrame({
    "Column": df.columns,
    "Data_Type": [str(df[c].dtype) for c in df.columns],
    "Missing_Count": [df[c].isna().sum() for c in df.columns],
    "Unique_Values": [df[c].nunique(dropna=True) for c in df.columns]
})
dictionary.to_csv(REPORT_DIR / "data_dictionary.csv", index=False)

with open(REPORT_DIR / "dataset_profile.txt", "w") as f:
    f.write(f"Rows: {len(df)}\n")
    f.write(f"Columns: {len(df.columns)}\n")
    f.write(f"Duplicate rows: {df.duplicated().sum()}\n")
    f.write(f"Column names: {df.columns.tolist()}\n")

print("\nInspection complete.")
print("Reports saved in the reports/ folder.")
