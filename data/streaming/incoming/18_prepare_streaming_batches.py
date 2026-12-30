from pathlib import Path
import pandas as pd

source = Path("data/processed/ev_charging_model_data.csv")
incoming = Path("data/streaming/incoming")
incoming.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(source)

required = [
    "Station Name", "Charging_Minutes", "Idle_Minutes",
    "Energy (kWh)", "Fee", "Start_Hour"
]
missing = [c for c in required if c not in df.columns]
if missing:
    raise ValueError(f"Missing required columns: {missing}")

df = df[required].copy()
df["Charging_Minutes"] = pd.to_numeric(df["Charging_Minutes"], errors="coerce")
df["Idle_Minutes"] = pd.to_numeric(df["Idle_Minutes"], errors="coerce")
df["Total_Minutes"] = df["Charging_Minutes"] + df["Idle_Minutes"]
df["Energy_kWh"] = pd.to_numeric(df["Energy (kWh)"], errors="coerce")
df["Fee"] = pd.to_numeric(df["Fee"], errors="coerce")
df["Start_Hour"] = pd.to_numeric(df["Start_Hour"], errors="coerce")

df = df.dropna(subset=["Charging_Minutes", "Total_Minutes"])
df = df[df["Charging_Minutes"] >= 0]
df = df[df["Total_Minutes"] >= df["Charging_Minutes"]]

stream = df.rename(columns={
    "Station Name": "station_name",
    "Charging_Minutes": "charging_minutes",
    "Total_Minutes": "total_minutes",
    "Energy_kWh": "energy_kwh",
    "Start_Hour": "start_hour"
})[
    ["station_name", "charging_minutes", "total_minutes",
     "energy_kwh", "Fee", "start_hour"]
].head(200).copy()

stream = stream.rename(columns={"Fee": "fee"})
stream.iloc[:100].to_csv(incoming / "batch_001.csv", index=False)
stream.iloc[100:200].to_csv(incoming / "batch_002.csv", index=False)

print("Prepared streaming input batches.")
print("Batch 1 rows:", len(stream.iloc[:100]))
print("Batch 2 rows:", len(stream.iloc[100:200]))
print("Incoming folder:", incoming.resolve())
