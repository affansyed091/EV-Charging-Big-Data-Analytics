from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]

enriched_path = BASE / "data/processed/ev_charging_enriched.csv"
idle_path = BASE / "data/processed/charging_sessions_with_idle_time.csv"
output_path = BASE / "data/processed/powerbi_ev_sessions.csv"

print("Loading source files...")

df = pd.read_csv(enriched_path, low_memory=False)

idle = pd.read_csv(
    idle_path,
    usecols=[
        "Station Name",
        "Start Date",
        "Total_Minutes",
        "Charging_Minutes",
        "Idle_Minutes",
    ],
    low_memory=False,
)

if len(df) != len(idle):
    raise ValueError("Source files have different row counts.")

if not df["Station Name"].equals(idle["Station Name"]):
    raise ValueError("Station order does not match.")

if not df["Start Date"].equals(idle["Start Date"]):
    raise ValueError("Start-date order does not match.")

print("Checking idle-time values...")

total = pd.to_timedelta(
    df["Total Duration (hh:mm:ss)"], errors="coerce"
).dt.total_seconds() / 60

charging = pd.to_timedelta(
    df["Charging Time (hh:mm:ss)"], errors="coerce"
).dt.total_seconds() / 60

calculated_idle = total - charging

if not np.allclose(
    calculated_idle.to_numpy(dtype=float),
    idle["Idle_Minutes"].to_numpy(dtype=float),
    equal_nan=True,
    atol=0.001,
):
    raise ValueError("Idle-time values do not match. Export stopped.")

print("Idle-time verification passed.")

# Parse dates and create time-analysis fields.
df["Session_Start"] = pd.to_datetime(
    df["Start Date"], format="%m/%d/%Y %H:%M", errors="coerce"
)

df["Session_End"] = pd.to_datetime(
    df["End Date"], format="%m/%d/%Y %H:%M", errors="coerce"
)

df["Charging_Minutes"] = charging
df["Total_Minutes"] = total
df["Idle_Minutes"] = calculated_idle

df["Idle_Data_Valid"] = (
    df["Idle_Minutes"].notna() & (df["Idle_Minutes"] >= 0)
).astype(int)

# Project-defined overstay threshold: more than 30 idle minutes.
df["Overstay"] = pd.Series(
    pd.NA, index=df.index, dtype="Int64"
)
valid_idle = df["Idle_Minutes"].notna() & (df["Idle_Minutes"] >= 0)
df.loc[valid_idle, "Overstay"] = (
    df.loc[valid_idle, "Idle_Minutes"] > 30
).astype("int64")

df["Start_Hour"] = df["Session_Start"].dt.hour
df["Day_Number"] = df["Session_Start"].dt.dayofweek
df["Day_Name"] = df["Session_Start"].dt.day_name()
df["Month_Number"] = df["Session_Start"].dt.month
df["Month_Name"] = df["Session_Start"].dt.month_name()
df["Year"] = df["Session_Start"].dt.year
df["Is_Weekend"] = (
    df["Session_Start"].dt.dayofweek >= 5
).astype(int)

# Rename the existing estimate so it is not confused with
# audited or actual business profit.
df["Estimated_Revenue_Cost_Difference_USD"] = (
    df["Estimated_Profit_USD"]
)

# Keep only fields needed for Power BI.
columns = [
    "Session_Start",
    "Session_End",
    "Year",
    "Month_Number",
    "Month_Name",
    "Day_Number",
    "Day_Name",
    "Start_Hour",
    "Is_Weekend",
    "Station Name",
    "Port Type",
    "Port Number",
    "Plug Type",
    "Model Number",
    "City",
    "State/Province",
    "Country",
    "Latitude",
    "Longitude",
    "Charging_Minutes",
    "Total_Minutes",
    "Idle_Minutes",
    "Idle_Data_Valid",
    "Overstay",
    "Energy (kWh)",
    "Fee",
    "Currency",
    "Season",
    "Unit_Price_Local_per_kWh",
    "Unit_Price_USD_per_kWh",
    "Unit_Cost_Rate_USD_per_kWh",
    "Estimated_Electricity_Cost_USD",
    "Estimated_Revenue_Cost_Difference_USD",
    "Unit_Price_Outlier_Flag",
    "Very_Low_Energy_Flag",
    "Currency_Review_Flag",
]

# Remove only exact duplicates across the complete enriched source
# record. Do not deduplicate using privacy-reduced Power BI columns.
exact_duplicates = int(df.duplicated().sum())
df = df.drop_duplicates(keep="first").copy()

print("Exact source duplicates removed:", exact_duplicates)

result = df[columns].copy()

# Export without personal identifiers.
output_path.parent.mkdir(parents=True, exist_ok=True)
result.to_csv(output_path, index=False)

print("\nPOWER BI DATASET CREATED")
print("Output:", output_path)
print("Rows:", len(result))
print("Columns:", len(result.columns))
print("Invalid idle records:", (result["Idle_Data_Valid"] == 0).sum())
print("Overstay sessions:", result["Overstay"].sum())
print(
    "Overstay rate:",
    round(result["Overstay"].mean() * 100, 2),
    "%",
)
print("Missing session start dates:", result["Session_Start"].isna().sum())
print(
    "USD sessions:",
    (result["Currency"] == "USD").sum(),
)
print(
    "File size:",
    round(output_path.stat().st_size / (1024 * 1024), 2),
    "MB",
)
print("\nSample:")
print(result.head(3).to_string(index=False))
