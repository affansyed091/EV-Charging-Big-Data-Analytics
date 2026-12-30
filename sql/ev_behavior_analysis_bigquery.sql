-- ============================================================
-- EV CHARGING POST-CHARGING BEHAVIOUR
-- BigQuery Standard SQL
-- Source: ev_charging_project.charging_sessions
-- Overstay threshold: Idle_Minutes > 30
-- ============================================================

-- Convert HH:MM:SS duration strings into seconds.
CREATE TEMP FUNCTION duration_seconds(value STRING)
RETURNS INT64
AS (
  CASE
    WHEN REGEXP_CONTAINS(TRIM(value), r'^\d+:\d{1,2}:\d{1,2}$')
    THEN
      SAFE_CAST(SPLIT(TRIM(value), ':')[SAFE_OFFSET(0)] AS INT64) * 3600
      + SAFE_CAST(SPLIT(TRIM(value), ':')[SAFE_OFFSET(1)] AS INT64) * 60
      + SAFE_CAST(SPLIT(TRIM(value), ':')[SAFE_OFFSET(2)] AS INT64)
    ELSE NULL
  END
);

-- Prepare analysis table.
-- Supports standard date strings and Excel serial date values.
-- Converts Palo Alto local dates using the historical Los Angeles timezone.

CREATE TEMP TABLE analyzed_sessions AS
WITH source_data AS (
  SELECT
    *,
    COALESCE(
      SAFE.PARSE_DATETIME('%m/%d/%Y %H:%M', TRIM(CAST(Start_Date AS STRING))),
      SAFE.PARSE_DATETIME('%m/%d/%Y %H:%M:%S', TRIM(CAST(Start_Date AS STRING))),
      CASE
        WHEN SAFE_CAST(TRIM(CAST(Start_Date AS STRING)) AS FLOAT64) IS NOT NULL
        THEN DATETIME_ADD(
          DATETIME '1899-12-30 00:00:00',
          INTERVAL CAST(
            ROUND(
              SAFE_CAST(TRIM(CAST(Start_Date AS STRING)) AS FLOAT64) * 86400
            ) AS INT64
          ) SECOND
        )
      END
    ) AS start_datetime,

    COALESCE(
      SAFE.PARSE_DATETIME('%m/%d/%Y %H:%M', TRIM(CAST(End_Date AS STRING))),
      SAFE.PARSE_DATETIME('%m/%d/%Y %H:%M:%S', TRIM(CAST(End_Date AS STRING))),
      CASE
        WHEN SAFE_CAST(TRIM(CAST(End_Date AS STRING)) AS FLOAT64) IS NOT NULL
        THEN DATETIME_ADD(
          DATETIME '1899-12-30 00:00:00',
          INTERVAL CAST(
            ROUND(
              SAFE_CAST(TRIM(CAST(End_Date AS STRING)) AS FLOAT64) * 86400
            ) AS INT64
          ) SECOND
        )
      END
    ) AS end_datetime,

    duration_seconds(
      CAST(Total_Duration_hh_mm_ss AS STRING)
    ) AS total_seconds,

    duration_seconds(
      CAST(Charging_Time_hh_mm_ss AS STRING)
    ) AS charging_seconds

  FROM `final-project-519213.ev_charging_project.charging_sessions`
),

calculated AS (
  SELECT
    *,
    TIMESTAMP(start_datetime, 'America/Los_Angeles') AS start_timestamp,
    TIMESTAMP(end_datetime, 'America/Los_Angeles') AS end_timestamp,
    SAFE_DIVIDE(total_seconds - charging_seconds, 60) AS Idle_Minutes
  FROM source_data
)

SELECT
  *,
  CASE
    WHEN total_seconds IS NULL
      OR charging_seconds IS NULL
      OR total_seconds < charging_seconds
    THEN NULL
    ELSE 1
  END AS Idle_Data_Valid,

  CASE
    WHEN total_seconds IS NULL
      OR charging_seconds IS NULL
      OR total_seconds < charging_seconds
    THEN NULL
    WHEN total_seconds - charging_seconds > 1800
    THEN 1
    ELSE 0
  END AS Overstay

FROM calculated;


-- ============================================================
-- 1. DATASET SUMMARY AND DATA QUALITY
-- ============================================================

SELECT
  COUNT(*) AS total_sessions,
  COUNTIF(Idle_Data_Valid = 1) AS valid_idle_sessions,
  COUNTIF(Idle_Data_Valid IS NULL) AS invalid_idle_sessions,
  COUNTIF(Overstay = 1) AS overstay_sessions,
  COUNTIF(Overstay = 0) AS non_overstay_sessions,
  ROUND(AVG(IF(Idle_Data_Valid = 1, Idle_Minutes, NULL)), 2)
    AS average_idle_minutes,
  ROUND(APPROX_QUANTILES(
    IF(Idle_Data_Valid = 1, Idle_Minutes, NULL), 100
  )[OFFSET(50)], 2) AS median_idle_minutes,
  COUNT(DISTINCT Station_Name) AS distinct_stations
FROM analyzed_sessions;


-- ============================================================
-- 2. HOURLY OVERSTAY ANALYSIS
-- ============================================================

SELECT
  EXTRACT(HOUR FROM start_timestamp AT TIME ZONE 'America/Los_Angeles') AS start_hour,
  COUNTIF(Idle_Data_Valid = 1) AS valid_sessions,
  COUNTIF(Overstay = 1) AS overstay_sessions,
  COUNTIF(Overstay = 0) AS non_overstay_sessions,
  ROUND(
    100 * SAFE_DIVIDE(
      COUNTIF(Overstay = 1),
      COUNTIF(Idle_Data_Valid = 1)
    ), 2
  ) AS overstay_rate_percent,
  ROUND(
    AVG(IF(Idle_Data_Valid = 1, Idle_Minutes, NULL)), 2
  ) AS average_idle_minutes
FROM analyzed_sessions
WHERE start_timestamp IS NOT NULL
GROUP BY start_hour
ORDER BY start_hour;


-- ============================================================
-- 3. DAILY OVERSTAY ANALYSIS
-- ============================================================

SELECT
  FORMAT_DATE('%A', DATE(start_timestamp, 'America/Los_Angeles')) AS day_name,
  EXTRACT(DAYOFWEEK FROM DATE(start_timestamp, 'America/Los_Angeles')) AS bigquery_day_number,
  COUNTIF(Idle_Data_Valid = 1) AS valid_sessions,
  COUNTIF(Overstay = 1) AS overstay_sessions,
  ROUND(
    100 * SAFE_DIVIDE(
      COUNTIF(Overstay = 1),
      COUNTIF(Idle_Data_Valid = 1)
    ), 2
  ) AS overstay_rate_percent,
  ROUND(
    AVG(IF(Idle_Data_Valid = 1, Idle_Minutes, NULL)), 2
  ) AS average_idle_minutes
FROM analyzed_sessions
WHERE start_timestamp IS NOT NULL
GROUP BY day_name, bigquery_day_number
ORDER BY bigquery_day_number;


-- ============================================================
-- 4. MONTHLY OVERSTAY ANALYSIS
-- ============================================================

SELECT
  EXTRACT(MONTH FROM DATETIME(start_timestamp, 'America/Los_Angeles')) AS month_number,
  FORMAT_DATETIME('%B', DATETIME(start_timestamp, 'America/Los_Angeles')) AS month_name,
  COUNTIF(Idle_Data_Valid = 1) AS valid_sessions,
  COUNTIF(Overstay = 1) AS overstay_sessions,
  ROUND(
    100 * SAFE_DIVIDE(
      COUNTIF(Overstay = 1),
      COUNTIF(Idle_Data_Valid = 1)
    ), 2
  ) AS overstay_rate_percent,
  ROUND(
    AVG(IF(Idle_Data_Valid = 1, Idle_Minutes, NULL)), 2
  ) AS average_idle_minutes
FROM analyzed_sessions
WHERE start_timestamp IS NOT NULL
GROUP BY month_number, month_name
ORDER BY month_number;


-- ============================================================
-- 5. STATION PERFORMANCE
-- ============================================================

SELECT
  Station_Name,
  COUNT(*) AS total_sessions,
  COUNTIF(Idle_Data_Valid = 1) AS valid_sessions,
  COUNTIF(Overstay = 1) AS overstay_sessions,
  ROUND(
    100 * SAFE_DIVIDE(
      COUNTIF(Overstay = 1),
      COUNTIF(Idle_Data_Valid = 1)
    ), 2
  ) AS overstay_rate_percent,
  ROUND(
    AVG(IF(Idle_Data_Valid = 1, Idle_Minutes, NULL)), 2
  ) AS average_idle_minutes
FROM analyzed_sessions
GROUP BY Station_Name
ORDER BY overstay_rate_percent DESC;


-- ============================================================
-- 6. IDLE TIME DISTRIBUTION
-- ============================================================

SELECT
  CASE
    WHEN Idle_Minutes = 0 THEN '0 minutes'
    WHEN Idle_Minutes > 0 AND Idle_Minutes <= 10 THEN '1-10 minutes'
    WHEN Idle_Minutes > 10 AND Idle_Minutes <= 30 THEN '11-30 minutes'
    WHEN Idle_Minutes > 30 AND Idle_Minutes <= 60 THEN '31-60 minutes'
    WHEN Idle_Minutes > 60 AND Idle_Minutes <= 120 THEN '61-120 minutes'
    ELSE 'Above 120 minutes'
  END AS idle_time_category,
  COUNT(*) AS session_count
FROM analyzed_sessions
WHERE Idle_Data_Valid = 1
GROUP BY idle_time_category
ORDER BY MIN(Idle_Minutes);


-- ============================================================
-- END OF BIGQUERY ANALYSIS
-- ============================================================
