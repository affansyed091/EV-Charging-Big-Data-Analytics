# Instructor Part Code: PENDING — replace when assigned.

import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, count

HDFS = "hdfs://localhost:9000"
USER_NAME = os.environ.get("USER", "codespace")

INPUT_PATH = f"{HDFS}/user/{USER_NAME}/input/chargepoint.csv"
OUTPUT_PATH = f"{HDFS}/user/{USER_NAME}/spark-test-output"

# Only non-identifying columns are written to the test output.
SAFE_COLUMNS = [
    "Station Name",
    "Start Date",
    "Energy (kWh)",
    "Port Type",
    "Plug Type",
]

spark = (
    SparkSession.builder
    .appName("EV-Charging-HDFS-Integration-Test")
    .master("local[*]")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

try:
    print("Spark version:", spark.version)
    print("Reading dataset from HDFS:", INPUT_PATH)

    df = (
        spark.read
        .option("header", True)
        .option("inferSchema", True)
        .csv(INPUT_PATH)
    )

    print("\n========== DATASET INFORMATION ==========")
    print("Total rows:", df.count())
    print("Total columns:", len(df.columns))

    missing_columns = [name for name in SAFE_COLUMNS if name not in df.columns]
    if missing_columns:
        raise ValueError(f"Required columns are missing: {missing_columns}")

    print("\n========== SAFE SAMPLE ==========")
    df.select(*SAFE_COLUMNS).show(5, truncate=False)

    print("\n========== STATION AGGREGATION ==========")
    station_summary = (
        df.groupBy("Station Name")
        .agg(count("*").alias("Total_Sessions"))
        .orderBy(col("Total_Sessions").desc())
    )
    station_summary.show(10, truncate=False)

    print("\n========== WRITE SAFE SAMPLE TO HDFS ==========")
    safe_sample = df.select(*SAFE_COLUMNS).limit(5)

    (
        safe_sample.write
        .mode("overwrite")
        .option("header", True)
        .csv(OUTPUT_PATH)
    )

    print("Safe sample written to:", OUTPUT_PATH)

    print("\n========== READ SAFE SAMPLE BACK ==========")
    check_df = (
        spark.read
        .option("header", True)
        .csv(OUTPUT_PATH)
    )

    rows_written = check_df.count()
    print("Rows successfully read back:", rows_written)
    print("Output columns:", check_df.columns)
    check_df.show(truncate=False)

    if rows_written != 5:
        raise RuntimeError(f"Expected 5 rows, found {rows_written}")

    if set(check_df.columns) != set(SAFE_COLUMNS):
        raise RuntimeError("Output contains unexpected or missing columns")

    forbidden_columns = {"User ID", "Driver Postal Code", "MAC Address"}
    if forbidden_columns.intersection(check_df.columns):
        raise RuntimeError("A sensitive identifier was found in the output")

    print("\nSPARK AND HDFS INTEGRATION TEST PASSED.")
    print("Privacy check passed: only the five approved columns were written.")

finally:
    spark.stop()
