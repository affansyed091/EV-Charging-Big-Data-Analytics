from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/ev_charging_model_data.csv"
FIGURES = ROOT / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

if not DATA.exists():
    raise FileNotFoundError(f"Processed dataset not found: {DATA}")

df = pd.read_csv(DATA)

required = {"Idle_Minutes", "Overstay"}
missing = required - set(df.columns)

if missing:
    raise ValueError(f"Missing required columns: {missing}")

df["Idle_Minutes"] = pd.to_numeric(
    df["Idle_Minutes"], errors="coerce"
)
df["Overstay"] = pd.to_numeric(
    df["Overstay"], errors="coerce"
)

df = df.dropna(subset=["Idle_Minutes", "Overstay"])
df = df[df["Idle_Minutes"] >= 0]

# 1. Idle-time distribution
p99 = df["Idle_Minutes"].quantile(0.99)
plot_data = df[df["Idle_Minutes"] <= p99]

plt.figure(figsize=(10, 6))
plt.hist(plot_data["Idle_Minutes"], bins=50, edgecolor="black")
plt.axvline(30, linestyle="--", linewidth=2,
            label="Project overstay threshold: 30 minutes")
plt.title("Distribution of EV Charging Session Idle Time")
plt.xlabel("Idle Time (minutes)")
plt.ylabel("Number of Sessions")
plt.legend()
plt.tight_layout()
plt.savefig(FIGURES / "idle_time_distribution.png", dpi=300)
plt.close()

# 2. Overstay class distribution
class_counts = df["Overstay"].value_counts().sort_index()
labels = [
    "Non-overstay (0)" if value == 0 else "Overstay (1)"
    for value in class_counts.index
]

plt.figure(figsize=(8, 6))
bars = plt.bar(labels, class_counts.values, edgecolor="black")
plt.title("EV Charging Sessions: Overstay vs Non-overstay")
plt.ylabel("Number of Sessions")

for bar, count in zip(bars, class_counts.values):
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        f"{count:,}",
        ha="center",
        va="bottom"
    )

plt.tight_layout()
plt.savefig(FIGURES / "overstay_class_distribution.png", dpi=300)
plt.close()

# 3. Threshold sensitivity analysis
thresholds = [15, 30, 45, 60, 90, 120]
total = len(df)

overstay_counts = [
    int((df["Idle_Minutes"] > threshold).sum())
    for threshold in thresholds
]

percentages = [
    count / total * 100
    for count in overstay_counts
]

plt.figure(figsize=(10, 6))
bars = plt.bar(
    [f">{threshold} min" for threshold in thresholds],
    percentages,
    edgecolor="black"
)
plt.title("Overstay Rate at Different Idle-Time Thresholds")
plt.xlabel("Idle-Time Threshold")
plt.ylabel("Sessions Above Threshold (%)")

for bar, percentage in zip(bars, percentages):
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        f"{percentage:.2f}%",
        ha="center",
        va="bottom"
    )

plt.tight_layout()
plt.savefig(FIGURES / "overstay_threshold_comparison.png", dpi=300)
plt.close()

print("\nEDA CHARTS CREATED SUCCESSFULLY")
print(f"Dataset rows used: {total:,}")
print(f"99th percentile idle time: {p99:.2f} minutes")

for threshold, count, percentage in zip(
    thresholds, overstay_counts, percentages
):
    print(
        f"Above {threshold:3} minutes: "
        f"{count:>8,} sessions ({percentage:.2f}%)"
    )

print("\nSaved charts:")
for filename in [
    "idle_time_distribution.png",
    "overstay_class_distribution.png",
    "overstay_threshold_comparison.png",
]:
    print(FIGURES / filename)
