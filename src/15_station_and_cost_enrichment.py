from pathlib import Path
import pandas as pd

RAW = Path("data/raw/ChargePoint Data CY20Q4.csv")
PROCESSED = Path("data/processed")
REPORTS = Path("reports")

PROCESSED.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW, low_memory=False)

def find_column(required_text):
    matches = [
        col for col in df.columns
        if required_text.lower() in str(col).lower()
    ]
    if not matches:
        raise ValueError(
            f"Could not find a column containing '{required_text}'. "
            f"Available columns: {list(df.columns)}"
        )
    return matches[0]

station_col = find_column("Station Name")
energy_col = find_column("Energy")
fee_col = find_column("Fee")
date_col = find_column("Start Date")

# --------------------------------------------------
# 1. Create a separate station-details dimension table
# --------------------------------------------------

station_fields = [
    "Station Name",
    "Org Name",
    "Address 1",
    "City",
    "State/Province",
    "Postal Code",
    "Country",
    "Latitude",
    "Longitude",
    "County",
]

available_fields = [
    col for col in station_fields if col in df.columns
]

station = (
    df[available_fields]
    .dropna(subset=["Station Name"])
    .groupby("Station Name", as_index=False)
    .agg({
        col: lambda values: (
            values.dropna().iloc[0]
            if not values.dropna().empty else pd.NA
        )
        for col in available_fields
        if col != "Station Name"
    })
)

station.to_csv(PROCESSED / "station_details.csv", index=False)

# --------------------------------------------------
# 2. Calculate unit price and estimated electricity cost
# --------------------------------------------------

df[energy_col] = pd.to_numeric(df[energy_col], errors="coerce")
df[fee_col] = pd.to_numeric(df[fee_col], errors="coerce")
df["_Start_Date"] = pd.to_datetime(df[date_col], errors="coerce")

# Currency-aware financial calculations.
df[energy_col] = pd.to_numeric(df[energy_col], errors="coerce")
df[fee_col] = pd.to_numeric(df[fee_col], errors="coerce")
df["_Start_Date"] = pd.to_datetime(df[date_col], errors="coerce")

currency_col = find_column("Currency")
currency = df[currency_col].astype("string").str.strip().str.upper()

valid_energy = df[energy_col].where(df[energy_col] > 0)

# Fee per kWh in the currency recorded in the original dataset.
df["Unit_Price_Local_per_kWh"] = df[fee_col] / valid_energy

# USD-specific price: do not assume missing or foreign currencies are USD.
is_usd = currency.eq("USD").fillna(False)
df["Unit_Price_USD_per_kWh"] = (
    df[fee_col].where(is_usd) / valid_energy
)

# Published Palo Alto E-2 small non-residential rate proxy.
# Reference tariff: FY2021 rates, not verified historical station bills.
# Summer: May-Oct; Winter: Nov-Apr.
summer_rate = 0.20853
winter_rate = 0.14624

month = df["_Start_Date"].dt.month

df["Season"] = pd.NA
df.loc[month.between(5, 10), "Season"] = "Summer"
df.loc[month.isin([11, 12, 1, 2, 3, 4]), "Season"] = "Winter"

df["Unit_Cost_Rate_USD_per_kWh"] = pd.NA
df.loc[is_usd & month.between(5, 10),
       "Unit_Cost_Rate_USD_per_kWh"] = summer_rate
df.loc[is_usd & month.isin([11, 12, 1, 2, 3, 4]),
       "Unit_Cost_Rate_USD_per_kWh"] = winter_rate

df["Estimated_Electricity_Cost_USD"] = (
    df[energy_col] * df["Unit_Cost_Rate_USD_per_kWh"]
)

df["Estimated_Profit_USD"] = (
    df[fee_col].where(is_usd)
    - df["Estimated_Electricity_Cost_USD"]
)

# Transparent data-quality flags; retain all original observations.
df["Unit_Price_Outlier_Flag"] = (
    df["Unit_Price_USD_per_kWh"] > 1.0
).fillna(False)

df["Very_Low_Energy_Flag"] = (
    df[energy_col] <= 0.1
).fillna(False)

df["Currency_Review_Flag"] = ~is_usd

# Save enriched session data separately.
df.drop(columns=["_Start_Date"]).to_csv(
    PROCESSED / "ev_charging_enriched.csv",
    index=False
)

# --------------------------------------------------
# 3. Save a concise calculation summary
# --------------------------------------------------

summary = pd.DataFrame([
    {
        "Metric": "Source sessions",
        "Value": len(df)
    },
    {
        "Metric": "Unique stations",
        "Value": df[station_col].nunique()
    },
    {
        "Metric": "Sessions with valid unit price",
        "Value": df["Unit_Price_USD_per_kWh"].notna().sum()
    },
    {
        "Metric": "Sessions with estimated electricity cost",
        "Value": df["Estimated_Electricity_Cost_USD"].notna().sum()
    },
    {
        "Metric": "USD sessions",
        "Value": (df[currency_col].astype("string").str.upper() == "USD").sum()
    },
    {
        "Metric": "Missing or non-USD currency sessions",
        "Value": df["Currency_Review_Flag"].sum()
    },
    {
        "Metric": "USD unit-price outliers above 1 USD/kWh",
        "Value": df["Unit_Price_Outlier_Flag"].sum()
    },
    {
        "Metric": "Very low energy sessions at or below 0.1 kWh",
        "Value": df["Very_Low_Energy_Flag"].sum()
    },
    {
        "Metric": "Sessions with missing or invalid energy",
        "Value": df[energy_col].isna().sum() + (df[energy_col] <= 0).sum()
    },
])

summary.to_csv(REPORTS / "station_cost_enrichment_summary.csv", index=False)

print("========== ENRICHMENT COMPLETE ==========")
print("Station table rows:", len(station))
print("Unique source stations:", df[station_col].nunique())
print("Enriched session rows:", len(df))
print("\nSummary:")
print(summary.to_string(index=False))

print("\nStation table:")
print(station.head().to_string(index=False))

print("\nUnit price sample:")
print(df[["Unit_Price_USD_per_kWh",
          "Unit_Cost_Rate_USD_per_kWh",
          "Estimated_Electricity_Cost_USD",
          "Estimated_Profit_USD"]].head(10).to_string(index=False))

print("\nFiles created:")
print(PROCESSED / "station_details.csv")
print(PROCESSED / "ev_charging_enriched.csv")
print(REPORTS / "station_cost_enrichment_summary.csv")
