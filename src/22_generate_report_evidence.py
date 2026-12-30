from pathlib import Path
import subprocess
import sys
import platform
import importlib.util
import csv
import json
import shutil
import os

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"

FOLDERS = [
    "01_environment",
    "02_dataset",
    "03_eda",
    "04_machine_learning",
    "05_hadoop_hdfs",
    "06_pyspark_sql",
    "07_streaming",
    "08_gradio",
    "09_powerbi",
    "10_architecture_final"
]
for folder in FOLDERS:
    (EVIDENCE / folder).mkdir(parents=True, exist_ok=True)

def run_cmd(args):
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=30)
        return (p.stdout + ("\n" + p.stderr if p.stderr else "")).strip()
    except Exception as e:
        return f"Could not run {' '.join(args)}: {e}"

def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(content), encoding="utf-8")

# Environment and repository evidence
env = [
    "PROJECT ENVIRONMENT SNAPSHOT",
    f"Project directory: {ROOT}",
    f"Python: {sys.version}",
    f"Platform: {platform.platform()}",
    f"Machine: {platform.machine()}",
    "",
    "GIT BRANCH",
    run_cmd(["git", "branch", "--show-current"]),
    "",
    "LATEST COMMIT",
    run_cmd(["git", "log", "-1", "--oneline"]),
    "",
    "GIT STATUS",
    run_cmd(["git", "status", "--short"]),
    "",
    "JAVA VERSION",
    run_cmd(["java", "-version"]),
    "",
    "HADOOP VERSION",
    run_cmd(["bash", "-lc", "hadoop version 2>&1 | head -n 3"]),
    "",
    "SPARK VERSION",
    run_cmd(["bash", "-lc", "python -c 'import pyspark; print(pyspark.__version__)'"]),
]
write_text(EVIDENCE / "01_environment" / "environment_snapshot.txt", "\n".join(env))

# Dataset inventory with CSV row counts and columns
data_roots = [ROOT / "data", ROOT / "reports"]
dataset_lines = ["DATASET AND REPORT FILE INVENTORY", "=" * 60]
for base in data_roots:
    if not base.exists():
        continue
    for path in sorted(base.rglob("*.csv")):
        if any(x in {".venv", "venv", "__pycache__"} for x in path.parts):
            continue
        try:
            with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.reader(f)
                header = next(reader, [])
                rows = sum(1 for _ in reader)
            dataset_lines += [
                "",
                f"File: {path.relative_to(ROOT)}",
                f"Rows: {rows}",
                f"Columns ({len(header)}): {', '.join(header)}",
                f"Bytes: {path.stat().st_size}"
            ]
        except Exception as e:
            dataset_lines += [f"{path}: ERROR {e}"]
write_text(EVIDENCE / "02_dataset" / "dataset_inventory.txt", "\n".join(dataset_lines))

# Data reconciliation note
recon = [
    "DATASET ROW-COUNT RECONCILIATION",
    "=" * 55,
    "The raw dataset and Power BI fact dataset should be compared.",
]
raw = ROOT / "data/raw/ChargePoint Data CY20Q4.csv"
pbi = ROOT / "data/processed/powerbi_ev_sessions.csv"
def csv_rows(p):
    if not p.exists():
        return None
    with p.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)
raw_n, pbi_n = csv_rows(raw), csv_rows(pbi)
recon += [f"Raw CSV rows: {raw_n}", f"Power BI fact CSV rows: {pbi_n}"]
if raw_n is not None and pbi_n is not None:
    recon += [f"Difference (raw minus Power BI): {raw_n - pbi_n}"]
    recon += ["Investigate the difference before claiming the datasets are identical."]
write_text(EVIDENCE / "02_dataset" / "row_count_reconciliation.txt", "\n".join(recon))

# Charts
if importlib.util.find_spec("pandas") is None or importlib.util.find_spec("matplotlib") is None:
    install_msg = (
        "Required packages are missing. Activate the project virtual environment and run:\n"
        "python -m pip install pandas matplotlib\n"
        "Then rerun this script."
    )
    write_text(EVIDENCE / "README_EVIDENCE_STATUS.txt", install_msg)
    print(install_msg)
    sys.exit(1)

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def read_csv(rel):
    p = ROOT / rel
    if not p.exists():
        print(f"Skipping missing file: {rel}")
        return None
    try:
        return pd.read_csv(p)
    except Exception as e:
        print(f"Could not read {rel}: {e}")
        return None

def save_bar(df, x, y, title, xlabel, ylabel, filename, rotate=0):
    if df is None or x not in df.columns or y not in df.columns:
        return
    d = df[[x, y]].dropna()
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(d[x].astype(str), pd.to_numeric(d[y], errors="coerce"))
    ax.set_title(title, weight="bold")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", labelrotation=rotate)
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    fig.savefig(EVIDENCE / filename, dpi=180, bbox_inches="tight")
    plt.close(fig)

# EDA charts
yearly = read_csv("reports/yearly_sessions.csv")
save_bar(yearly, "Year", "Sessions", "EV Charging Sessions by Year",
         "Year", "Sessions", "03_eda/yearly_sessions.png")

hourly = read_csv("reports/hourly_overstay_analysis.csv")
save_bar(hourly, "start_hour", "overstay_rate_percent",
         "Overstay Rate by Start Hour", "Start hour", "Overstay rate (%)",
         "03_eda/hourly_overstay_rate.png")

daily = read_csv("reports/daily_overstay_analysis.csv")
save_bar(daily, "day_name", "overstay_rate_percent",
         "Overstay Rate by Day of Week", "Day", "Overstay rate (%)",
         "03_eda/daily_overstay_rate.png")

monthly = read_csv("reports/monthly_overstay_analysis.csv")
save_bar(monthly, "month_name", "overstay_rate_percent",
         "Overstay Rate by Month", "Month", "Overstay rate (%)",
         "03_eda/monthly_overstay_rate.png", rotate=30)

# Classification comparison
clf = read_csv("reports/classification_model_comparison.csv")
if clf is not None and "Model" in clf.columns:
    metrics = [c for c in ["Accuracy", "Precision", "Recall", "F1_Score", "ROC_AUC"] if c in clf.columns]
    if metrics:
        d = clf.set_index("Model")[metrics].apply(pd.to_numeric, errors="coerce")
        ax = d.plot(kind="bar", figsize=(11, 6))
        ax.set_title("Classification Model Comparison", weight="bold")
        ax.set_ylabel("Score")
        ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=.25)
        plt.xticks(rotation=0)
        plt.tight_layout()
        plt.savefig(EVIDENCE / "04_machine_learning" / "classification_model_comparison.png",
                    dpi=180, bbox_inches="tight")
        plt.close()

# Pre-charge classification comparison if present
pre = read_csv("reports/precharge_classification_results.csv")
if pre is not None and {"Model", "Evaluation"}.issubset(pre.columns):
    metrics = [c for c in ["Accuracy", "Precision", "Recall", "F1", "ROC_AUC"] if c in pre.columns]
    if metrics:
        for evaluation, part in pre.groupby("Evaluation"):
            d = part.set_index("Model")[metrics].apply(pd.to_numeric, errors="coerce")
            if not d.empty:
                ax = d.plot(kind="bar", figsize=(11, 6))
                ax.set_title(f"Pre-charge Classification — {evaluation}", weight="bold")
                ax.set_ylabel("Score")
                ax.set_ylim(0, 1)
                ax.grid(axis="y", alpha=.25)
                plt.xticks(rotation=0)
                plt.tight_layout()
                safe = "".join(c if c.isalnum() else "_" for c in str(evaluation))
                plt.savefig(EVIDENCE / "04_machine_learning" / f"precharge_{safe}.png",
                            dpi=180, bbox_inches="tight")
                plt.close()

# Regression actual vs predicted
pred = read_csv("reports/regression_prediction_sample.csv")
if pred is not None and {"Actual_Idle_Minutes", "Predicted_Idle_Minutes"}.issubset(pred.columns):
    d = pred.dropna()
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.scatter(d["Actual_Idle_Minutes"], d["Predicted_Idle_Minutes"], alpha=.45, s=14)
    lo = min(d["Actual_Idle_Minutes"].min(), d["Predicted_Idle_Minutes"].min())
    hi = max(d["Actual_Idle_Minutes"].max(), d["Predicted_Idle_Minutes"].max())
    ax.plot([lo, hi], [lo, hi], linestyle="--")
    ax.set_title("Actual vs Predicted Idle Time")
    ax.set_xlabel("Actual idle time (minutes)")
    ax.set_ylabel("Predicted idle time (minutes)")
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(EVIDENCE / "04_machine_learning" / "regression_actual_vs_predicted.png",
                dpi=180, bbox_inches="tight")
    plt.close(fig)

# Financial comparison
fin = read_csv("reports/financial_analysis_usd.csv")
if fin is not None and "Season" in fin.columns:
    cols = [c for c in ["estimated_revenue_usd", "estimated_electricity_cost_usd"] if c in fin.columns]
    if cols:
        d = fin.set_index("Season")[cols].apply(pd.to_numeric, errors="coerce")
        ax = d.plot(kind="bar", figsize=(9, 5.5))
        ax.set_title("USD Fee Revenue and Estimated Electricity Cost by Season")
        ax.set_ylabel("USD")
        ax.grid(axis="y", alpha=.25)
        plt.xticks(rotation=0)
        plt.tight_layout()
        plt.savefig(EVIDENCE / "10_architecture_final" / "seasonal_financial_comparison.png",
                    dpi=180, bbox_inches="tight")
        plt.close()

# Architecture diagram
fig, ax = plt.subplots(figsize=(14, 8))
ax.axis("off")
nodes = [
    (0.05, .72, .18, .16, "ChargePoint CSV\n259,415 source rows"),
    (.30, .72, .18, .16, "Python Data Prep\nCleaning + Features"),
    (.55, .72, .18, .16, "HDFS + PySpark\nSpark SQL + Privacy"),
    (.80, .72, .16, .16, "Reports + Models\nCSV / Joblib"),
    (.12, .30, .20, .17, "ML Models\nClassification + Regression"),
    (.40, .30, .20, .17, "Gradio Apps\nOverstay + Idle Time"),
    (.68, .30, .22, .17, "Power BI\n4 dashboard pages"),
]
for x, y, w, h, label in nodes:
    rect = plt.Rectangle((x, y), w, h, fill=False, linewidth=1.8)
    ax.add_patch(rect)
    ax.text(x+w/2, y+h/2, label, ha="center", va="center", fontsize=10)
for start, end in [
    ((.23,.80),(.30,.80)), ((.48,.80),(.55,.80)), ((.73,.80),(.80,.80)),
    ((.88,.72),(.78,.47)), ((.64,.72),(.52,.47)), ((.40,.72),(.23,.47))
]:
    ax.annotate("", xy=end, xytext=start, arrowprops=dict(arrowstyle="->", lw=1.5))
ax.text(.5, .96, "EV Charging Post-Charging Behaviour — Project Architecture",
        ha="center", va="center", fontsize=15, weight="bold")
ax.text(.5, .12, "Evidence-based analytical workflow; diagram is a project overview, not a deployment topology.",
        ha="center", fontsize=9)
fig.savefig(EVIDENCE / "10_architecture_final" / "project_architecture.png",
            dpi=200, bbox_inches="tight")
plt.close(fig)

# Screenshot guide
guide = """# Manual screenshot checklist

Save genuine screenshots in the folders below. Do not recreate terminal/application screenshots.

## 01_environment
1. Codespaces terminal showing Python version.
2. Terminal showing Java and Hadoop version.
3. Terminal showing Spark/PySpark version.

## 02_dataset
4. Dataset profile or data dictionary output.
5. CSV row-count / columns evidence.
6. Data quality or missing-value report.

## 05_hadoop_hdfs
7. Terminal showing HDFS service status.
8. Terminal showing HDFS input directory and source file.
9. Terminal showing Spark HDFS read count and output write/read test.

## 06_pyspark_sql
10. Terminal or output showing Spark SQL analytical summaries.

## 07_streaming
11. Terminal showing Structured Streaming query running.
12. Terminal showing both micro-batches processed and Parquet output.

## 08_gradio
13. Overstay Gradio app open with a sample prediction.
14. Idle-time Gradio app open with a sample prediction.

## 09_powerbi
15. Executive Overview page.
16. Idle Time & Overstay page.
17. Station Performance page.
18. Revenue & Estimated Cost page.
19. Model view showing FactSessions to DimStation relationship.
20. DAX measures pane or representative measures.

## Important
- Capture the actual application window, not a recreated image.
- Hide personal information, tokens, usernames and private paths where appropriate.
- Use readable zoom and include the application title.
- Save PNG files using the numbered names above.
"""
write_text(EVIDENCE / "SCREENSHOT_CHECKLIST.md", guide)

# Status summary
generated = sorted(str(p.relative_to(EVIDENCE)) for p in EVIDENCE.rglob("*") if p.is_file())
summary = [
    "EVIDENCE GENERATION SUMMARY",
    "=" * 45,
    f"Project root: {ROOT}",
    f"Generated files: {len(generated)}",
    "",
    *generated,
    "",
    "Manual screenshots are listed in SCREENSHOT_CHECKLIST.md.",
    "This script does not fabricate screenshots of running applications."
]
write_text(EVIDENCE / "README_EVIDENCE_STATUS.txt", "\n".join(summary))

print("\nEvidence generation finished.")
print(f"Evidence folder: {EVIDENCE}")
print(f"Generated files: {len(generated)}")
print("Next: open evidence/SCREENSHOT_CHECKLIST.md and capture the requested real screenshots.")
