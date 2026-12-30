from pathlib import Path
from pyspark.sql import SparkSession

ROOT = Path("/workspaces/Final-Project")
REPORTS = ROOT / "reports"
SQL_DIR = ROOT / "sql"
REPORTS.mkdir(exist_ok=True)
SQL_DIR.mkdir(exist_ok=True)

spark = (
    SparkSession.builder
    .appName("EV-Charging-Spark-SQL-Analysis")
    .master("local[*]")
    .config("spark.driver.host", "127.0.0.1")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

# Use the existing privacy-protected HDFS dataset.
hdfs_path = (
    "hdfs:///user/codespace/ev_project/"
    "processed/privacy_protected_sessions/*.csv"
)

sessions = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv(hdfs_path)
)

sessions.createOrReplaceTempView("charging_sessions")

# Parse the original session start date.
spark.sql("""
CREATE OR REPLACE TEMP VIEW session_time AS
SELECT
    *,
    to_timestamp(trim(`Start Date`), 'M/d/yyyy H:mm') AS start_timestamp
FROM charging_sessions
""")

# SQL queries are also saved separately for project documentation.
queries = {
    "hourly_overstay_analysis": """
SELECT
    hour(start_timestamp) AS start_hour,
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END) AS overstay_sessions,
    ROUND(
        100.0 * SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END)
        / COUNT(*), 2
    ) AS overstay_rate_percent,
    ROUND(AVG(Idle_Minutes), 2) AS average_idle_minutes
FROM session_time
WHERE start_timestamp IS NOT NULL
GROUP BY hour(start_timestamp)
ORDER BY start_hour
""",

    "daily_overstay_analysis": """
SELECT
    CASE
        WHEN dayofweek(start_timestamp) = 2 THEN 'Monday'
        WHEN dayofweek(start_timestamp) = 3 THEN 'Tuesday'
        WHEN dayofweek(start_timestamp) = 4 THEN 'Wednesday'
        WHEN dayofweek(start_timestamp) = 5 THEN 'Thursday'
        WHEN dayofweek(start_timestamp) = 6 THEN 'Friday'
        WHEN dayofweek(start_timestamp) = 7 THEN 'Saturday'
        WHEN dayofweek(start_timestamp) = 1 THEN 'Sunday'
    END AS day_name,
    (dayofweek(start_timestamp) + 5) % 7 AS day_number,
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END) AS overstay_sessions,
    ROUND(
        100.0 * SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END)
        / COUNT(*), 2
    ) AS overstay_rate_percent,
    ROUND(AVG(Idle_Minutes), 2) AS average_idle_minutes
FROM session_time
WHERE start_timestamp IS NOT NULL
GROUP BY dayofweek(start_timestamp)
ORDER BY day_number
""",

    "monthly_overstay_analysis": """
SELECT
    month(start_timestamp) AS month_number,
    date_format(start_timestamp, 'MMMM') AS month_name,
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END) AS overstay_sessions,
    ROUND(
        100.0 * SUM(CASE WHEN Overstay = 1 THEN 1 ELSE 0 END)
        / COUNT(*), 2
    ) AS overstay_rate_percent,
    ROUND(AVG(Idle_Minutes), 2) AS average_idle_minutes
FROM session_time
WHERE start_timestamp IS NOT NULL
GROUP BY month(start_timestamp), date_format(start_timestamp, 'MMMM')
ORDER BY month_number
"""
}

sql_text = """-- EV Charging Post-Charging Behaviour: Spark SQL Analysis
-- Source: privacy-protected charging sessions stored in HDFS.
-- Overstay is project-defined as Idle_Minutes > 30.

CREATE OR REPLACE TEMP VIEW session_time AS
SELECT *,
       to_timestamp(trim(`Start Date`), 'M/d/yyyy H:mm') AS start_timestamp
FROM charging_sessions;

"""

for name, query in queries.items():
    sql_text += f"\n-- {name.replace('_', ' ').title()}\n{query.strip()};\n"

(SQL_DIR / "ev_behavior_analysis.sql").write_text(
    sql_text, encoding="utf-8"
)

# Execute and save the three time-based analyses.
for name, query in queries.items():
    print(f"\n========== {name.upper()} ==========")
    result = spark.sql(query)
    result.show(30, truncate=False)
    result.toPandas().to_csv(
        REPORTS / f"{name}.csv",
        index=False
    )
    print(f"Saved: reports/{name}.csv")

# Financial analysis: use the enriched local dataset.
# Only USD sessions are included in monetary totals.
financial_path = str(ROOT / "data/processed/ev_charging_enriched.csv")

financial = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv("file://" + financial_path)
)
financial.createOrReplaceTempView("enriched_sessions")

financial_query = """
SELECT
    Season,
    COUNT(*) AS usd_sessions,
    ROUND(SUM(Fee), 2) AS estimated_revenue_usd,
    ROUND(SUM(Estimated_Electricity_Cost_USD), 2)
        AS estimated_electricity_cost_usd,
    ROUND(SUM(Estimated_Profit_USD), 2)
        AS estimated_profit_usd,
    ROUND(AVG(Unit_Price_USD_per_kWh), 4)
        AS average_fee_per_kwh_usd,
    SUM(CASE WHEN Unit_Price_Outlier_Flag = 1 THEN 1 ELSE 0 END)
        AS unit_price_outlier_sessions
FROM enriched_sessions
WHERE Currency = 'USD'
GROUP BY Season
ORDER BY Season
"""

financial_summary_query = """
SELECT
    COUNT(*) AS usd_sessions,
    ROUND(SUM(Fee), 2) AS estimated_revenue_usd,
    ROUND(SUM(Estimated_Electricity_Cost_USD), 2)
        AS estimated_electricity_cost_usd,
    ROUND(SUM(Estimated_Profit_USD), 2)
        AS estimated_profit_usd,
    SUM(CASE WHEN Unit_Price_Outlier_Flag = 1 THEN 1 ELSE 0 END)
        AS unit_price_outlier_sessions,
    SUM(CASE WHEN Very_Low_Energy_Flag = 1 THEN 1 ELSE 0 END)
        AS very_low_energy_sessions
FROM enriched_sessions
WHERE Currency = 'USD'
"""

print("\n========== USD FINANCIAL ANALYSIS BY SEASON ==========")
financial_result = spark.sql(financial_query)
financial_result.show(20, truncate=False)
financial_result.toPandas().to_csv(
    REPORTS / "financial_analysis_usd.csv", index=False
)

print("\n========== USD FINANCIAL SUMMARY ==========")
summary_result = spark.sql(financial_summary_query)
summary_result.show(truncate=False)
summary_result.toPandas().to_csv(
    REPORTS / "financial_summary_usd.csv", index=False
)

spark.stop()
print("\nSpark SQL analysis completed.")
