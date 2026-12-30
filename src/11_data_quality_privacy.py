# Instructor Part Code: PENDING — replace when assigned.

import os
import re

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, trim, when, count, sum as spark_sum, avg,
    sha2, concat, lit, substring, round as spark_round,
    to_timestamp, regexp_extract, hour, minute, second
)

HDFS = "hdfs://localhost:9000"
USER_NAME = os.environ.get("USER", "codespace")

INPUT_PATH = f"{HDFS}/user/{USER_NAME}/input/chargepoint.csv"
OUTPUT_BASE = f"{HDFS}/user/{USER_NAME}/ev_project"

SALT = os.environ.get("EV_PRIVACY_SALT")
if not SALT:
    raise RuntimeError(
        "Set EV_PRIVACY_SALT before running this script. "
        "Use a private random value and do not commit it to Git."
    )

spark = (
    SparkSession.builder
    .appName("EV-Data-Quality-Privacy-Bias")
    .master("local[*]")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

print("\n========== LOAD DATA FROM HDFS ==========")

df = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv(INPUT_PATH)
)


def resolve_column(candidates):
    normalized = {
        re.sub(r"[^a-z0-9]", "", name.lower()): name
        for name in df.columns
    }

    for candidate in candidates:
        key = re.sub(r"[^a-z0-9]", "", candidate.lower())
        if key in normalized:
            return normalized[key]

    for candidate in candidates:
        key = re.sub(r"[^a-z0-9]", "", candidate.lower())
        for actual_key, actual_name in normalized.items():
            if key in actual_key or actual_key in key:
                return actual_name

    raise ValueError(
        f"Could not find any of {candidates}. "
        f"Available columns: {df.columns}"
    )


start_col = resolve_column(["Start Date"])
end_col = resolve_column(["End Date"])
station_col = resolve_column(["Station Name"])
energy_col = resolve_column(["Energy (kWh)", "Energy"])
fee_col = resolve_column(["Fee"])
user_col = resolve_column(["User ID"])
postal_col = resolve_column(["Driver Postal Code"])
total_col = resolve_column(["Total Duration (hh:mm:ss)"])
charging_col = resolve_column(["Charging Time (hh:mm:ss)"])

port_col = resolve_column(["Port Type"])

print("Rows:", df.count())
print("Columns:", len(df.columns))
print("Resolved fields:", {
    "start": start_col,
    "end": end_col,
    "station": station_col,
    "energy": energy_col,
    "fee": fee_col,
    "user": user_col,
    "postal": postal_col,
    "total_duration": total_col,
    "charging_duration": charging_col
})

# The source dates look like: 7/29/2011 20:17.
# The source duration strings look like: 3:03:32.
# Spark inferred Charging Time as a timestamp, so only its
# hour/minute/second components are used.

total_text = col(total_col).cast("string")
total_hours = regexp_extract(total_text, r"^(\d+):(\d{2}):(\d{2})$", 1)
total_minutes = regexp_extract(total_text, r"^(\d+):(\d{2}):(\d{2})$", 2)
total_seconds = regexp_extract(total_text, r"^(\d+):(\d{2}):(\d{2})$", 3)

work = (
    df
    .withColumn(
        "_start_ts",
        to_timestamp(col(start_col).cast("string"), "M/d/yyyy H:mm")
    )
    .withColumn(
        "_end_ts",
        to_timestamp(col(end_col).cast("string"), "M/d/yyyy H:mm")
    )
    .withColumn(
        "_total",
        when(
            total_hours != "",
            total_hours.cast("double") * 60
            + total_minutes.cast("double")
            + total_seconds.cast("double") / 60
        )
    )
    .withColumn(
        "_charging",
        hour(col(charging_col)).cast("double") * 60
        + minute(col(charging_col)).cast("double")
        + second(col(charging_col)).cast("double") / 60
    )
    .withColumn("_energy", col(energy_col).cast("double"))
    .withColumn("_fee", col(fee_col).cast("double"))
    .withColumn(
        "Idle_Minutes",
        col("_total") - col("_charging")
    )
    .withColumn(
        "Overstay",
        when(col("Idle_Minutes") > 30, 1).otherwise(0)
    )
)

print("\n========== PARSING VALIDATION ==========")
work.select(
    col(start_col).alias("Original_Start"),
    col("_start_ts").alias("Parsed_Start"),
    col(total_col).alias("Original_Total_Duration"),
    col("_total").alias("Total_Minutes"),
    col(charging_col).alias("Original_Charging_Time"),
    col("_charging").alias("Charging_Minutes"),
    col("Idle_Minutes")
).show(5, truncate=False)

print("\n========== DATA QUALITY RULES ==========")

rules = [
    ("01_missing_start_date", col(start_col).isNull()),
    ("02_missing_end_date", col(end_col).isNull()),
    ("03_invalid_start_timestamp", col("_start_ts").isNull()),
    ("04_invalid_end_timestamp", col("_end_ts").isNull()),
    ("05_negative_total_duration", col("_total") < 0),
    ("06_negative_charging_duration", col("_charging") < 0),
    ("07_negative_energy", col("_energy") < 0),
    ("08_negative_fee", col("_fee") < 0),
    ("16_missing_energy", col("_energy").isNull()),
    ("17_missing_fee", col("_fee").isNull()),
    (
        "09_missing_station_name",
        col(station_col).isNull()
        | (trim(col(station_col).cast("string")) == "")
    ),
    ("10_missing_user_id", col(user_col).isNull()),
    ("11_negative_idle_duration", col("Idle_Minutes") < 0),
    ("12_end_before_start", col("_end_ts") < col("_start_ts")),
    ("14_invalid_total_duration_format", col("_total").isNull()),
    ("15_invalid_charging_duration", col("_charging").isNull()),
]

total_rows = work.count()
quality_results = []

for rule_name, condition in rules:
    failures = work.filter(condition).count()
    quality_results.append(
        (rule_name, int(failures), int(total_rows - failures))
    )
    print(
        f"{rule_name}: {failures} failures; "
        f"{total_rows - failures} passed"
    )

duplicate_rows = total_rows - work.dropDuplicates().count()
quality_results.append(
    ("13_duplicate_rows", int(duplicate_rows),
     int(total_rows - duplicate_rows))
)
print("13_duplicate_rows:", duplicate_rows)

quality_df = spark.createDataFrame(
    quality_results,
    ["Rule", "Failure_Count", "Passed_Count"]
)

quality_df = quality_df.withColumn(
    "Failure_Percent",
    spark_round(col("Failure_Count") * 100 / lit(total_rows), 2)
)

quality_df.write.mode("overwrite").option("header", True).csv(
    f"{OUTPUT_BASE}/reports/data_quality"
)

print("\n========== CLEAN DATA ==========")

# Remove exact duplicates and records with invalid timestamps,
# invalid duration values, negative values or negative idle time.
clean = (
    work
    .dropDuplicates()
    .filter(col("_start_ts").isNotNull())
    .filter(col("_end_ts").isNotNull())
    .filter(col("_end_ts") >= col("_start_ts"))
    .filter(col("_total").isNotNull() & (col("_total") >= 0))
    .filter(col("_charging").isNotNull() & (col("_charging") >= 0))
    .filter(col("_energy").isNotNull() & (col("_energy") >= 0))
    .filter(col("Idle_Minutes").isNotNull() & (col("Idle_Minutes") >= 0))
)

clean_count = clean.count()

print("Original rows:", total_rows)
print("Rows after cleaning:", clean_count)
print("Rows removed:", total_rows - clean_count)

if clean_count == 0:
    raise RuntimeError(
        "Cleaning produced zero rows. Do not use the output; investigate parsing."
    )

print("\n========== PRIVACY PROTECTION ==========")

# Salted SHA-256 hash. The original user identifier is removed.
protected = (
    clean
    .withColumn(
        "User_ID_Hash",
        when(
            col(user_col).isNotNull(),
            sha2(
                concat(lit(SALT), col(user_col).cast("string")),
                256
            )
        )
    )
    .drop(
        user_col,
        postal_col,
        "MAC Address",
        "EVSE ID",
        "System S/N",
        "Plug In Event Id"
    )
    .drop(
        "_start_ts", "_end_ts", "_total", "_charging",
        "_energy", "_fee"
    )
)

protected.write.mode("overwrite").option("header", True).csv(
    f"{OUTPUT_BASE}/processed/privacy_protected_sessions"
)

print("Original user identifier removed from protected output.")
print("Driver postal code and infrastructure identifiers removed.")

print("\n========== OVERSTAY CLASS DISTRIBUTION ==========")

class_summary = (
    clean.groupBy("Overstay")
    .agg(count("*").alias("Session_Count"))
    .withColumn(
        "Percentage",
        spark_round(col("Session_Count") * 100 / lit(clean_count), 2)
    )
)

class_summary.show()
class_summary.write.mode("overwrite").option("header", True).csv(
    f"{OUTPUT_BASE}/reports/overstay_class_distribution"
)

print("\n========== STATION-LEVEL BIAS CHECK ==========")

station_bias = (
    clean.groupBy(station_col)
    .agg(
        count("*").alias("Total_Sessions"),
        spark_sum("Overstay").alias("Overstay_Sessions"),
        spark_round(avg("Idle_Minutes"), 2).alias("Average_Idle_Minutes")
    )
    .withColumn(
        "Overstay_Rate_Percent",
        spark_round(
            col("Overstay_Sessions") * 100 / col("Total_Sessions"), 2
        )
    )
    .orderBy(col("Overstay_Rate_Percent").desc())
)

station_bias.show(20, truncate=False)
station_bias.write.mode("overwrite").option("header", True).csv(
    f"{OUTPUT_BASE}/reports/station_overstay_comparison"
)

print("\n========== PORT-TYPE BIAS CHECK ==========")

port_bias = (
    clean.groupBy(port_col)
    .agg(
        count("*").alias("Total_Sessions"),
        spark_sum("Overstay").alias("Overstay_Sessions"),
        spark_round(avg("Idle_Minutes"), 2).alias("Average_Idle_Minutes")
    )
    .withColumn(
        "Overstay_Rate_Percent",
        spark_round(
            col("Overstay_Sessions") * 100 / col("Total_Sessions"), 2
        )
    )
)

port_bias.show(truncate=False)
port_bias.write.mode("overwrite").option("header", True).csv(
    f"{OUTPUT_BASE}/reports/port_type_overstay_comparison"
)

print("\n========== OUTPUT LOCATIONS ==========")
print(f"{OUTPUT_BASE}/reports/data_quality")
print(f"{OUTPUT_BASE}/processed/privacy_protected_sessions")
print(f"{OUTPUT_BASE}/reports/overstay_class_distribution")
print(f"{OUTPUT_BASE}/reports/station_overstay_comparison")
print(f"{OUTPUT_BASE}/reports/port_type_overstay_comparison")

print("\nDATA QUALITY, PRIVACY AND BIAS CHECKS COMPLETED.")

spark.stop()
