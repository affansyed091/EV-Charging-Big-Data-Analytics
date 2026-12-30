from pathlib import Path
from pyspark.sql import SparkSession

ROOT = Path("/workspaces/Final-Project")
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

spark = (
    SparkSession.builder
    .appName("EV-USD-Financial-SQL")
    .master("local[*]")
    .config("spark.driver.host", "127.0.0.1")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

# Explicit file:// URI forces Spark to read the local Codespace file.
local_file = (ROOT / "data/processed/ev_charging_enriched.csv").resolve().as_uri()

df = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv(local_file)
)

df.createOrReplaceTempView("enriched_sessions")

query = """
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

summary_query = """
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
result = spark.sql(query)
result.show(20, truncate=False)
result.toPandas().to_csv(
    REPORTS / "financial_analysis_usd.csv", index=False
)

print("\n========== USD FINANCIAL SUMMARY ==========")
summary = spark.sql(summary_query)
summary.show(truncate=False)
summary.toPandas().to_csv(
    REPORTS / "financial_summary_usd.csv", index=False
)

spark.stop()
print("\nFinancial SQL analysis completed successfully.")
