-- EV Charging Post-Charging Behaviour: Spark SQL Analysis
-- Source: privacy-protected charging sessions stored in HDFS.
-- Overstay is project-defined as Idle_Minutes > 30.

CREATE OR REPLACE TEMP VIEW session_time AS
SELECT *,
       to_timestamp(trim(`Start Date`), 'M/d/yyyy H:mm') AS start_timestamp
FROM charging_sessions;


-- Hourly Overstay Analysis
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
ORDER BY start_hour;

-- Daily Overstay Analysis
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
ORDER BY day_number;

-- Monthly Overstay Analysis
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
ORDER BY month_number;
