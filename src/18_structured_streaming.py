from pathlib import Path
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, DoubleType
)
from pyspark.sql.functions import col, greatest, lit, when

BASE = Path("data/streaming")
INCOMING = (BASE / "incoming").resolve().as_uri()
OUTPUT = (BASE / "processed_parquet").resolve().as_uri()
CHECKPOINT = (BASE / "checkpoint").resolve().as_uri()

schema = StructType([
    StructField("station_name", StringType(), True),
    StructField("charging_minutes", DoubleType(), True),
    StructField("total_minutes", DoubleType(), True),
    StructField("energy_kwh", DoubleType(), True),
    StructField("fee", DoubleType(), True),
    StructField("start_hour", DoubleType(), True),
])

spark = (
    SparkSession.builder
    .appName("EVChargingStructuredStreaming")
    .master("local[*]")
    .config("spark.driver.host", "127.0.0.1")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

incoming = (
    spark.readStream
    .schema(schema)
    .option("header", "true")
    .option("maxFilesPerTrigger", 1)
    .csv(INCOMING)
)

processed = (
    incoming
    .withColumn(
        "idle_minutes",
        greatest(col("total_minutes") - col("charging_minutes"), lit(0.0))
    )
    .withColumn(
        "overstay",
        when(col("idle_minutes") > 30, 1).otherwise(0)
    )
    .withColumn("overstay_threshold_minutes", lit(30))
)

query = (
    processed.writeStream
    .format("parquet")
    .outputMode("append")
    .option("path", OUTPUT)
    .option("checkpointLocation", CHECKPOINT)
    .trigger(availableNow=True)
    .start()
)

query.awaitTermination()

result = spark.read.parquet(OUTPUT)
print("\n========== STRUCTURED STREAMING RESULTS ==========")
print("Processed rows:", result.count())
result.groupBy("overstay").count().orderBy("overstay").show()
result.select(
    "station_name", "charging_minutes", "total_minutes",
    "idle_minutes", "overstay"
).show(10, truncate=False)

print("Output:", OUTPUT)
print("Checkpoint:", CHECKPOINT)
spark.stop()
