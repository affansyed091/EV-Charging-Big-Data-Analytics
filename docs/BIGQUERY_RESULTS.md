# BigQuery Analysis Results

## Project
Post-Charging Behaviour: Predicting Overstay and Idle Time at Electric Vehicle Charging Stations.

## Source
- Google Cloud project: final-project-519213
- Dataset: ev_charging_project
- Table: charging_sessions
- Source records: 259,415
- Source columns: 33
- Format: Parquet

## Verified dataset summary

| Metric | Result |
|---|---:|
| Total sessions | 259,415 |
| Valid idle sessions | 259,370 |
| Invalid idle sessions | 45 |
| Overstay sessions | 52,929 |
| Non-overstay sessions | 206,441 |
| Average idle time | 29.30 minutes |
| Median idle time | 0.43 minutes |
| Distinct stations | 47 |
| Overstay rate | 20.41% |

## Methodology

Idle time is calculated as total session duration minus actual charging duration.

Overstay is classified when valid idle time exceeds 30 minutes.

Invalid records are excluded from the overstay-rate denominator.

## Validation

Valid idle sessions:
259,370

Overstay + non-overstay:
52,929 + 206,441 = 259,370

The classification counts reconcile correctly.

## Interpretation

The analysis identified 52,929 overstay sessions among 259,370 valid idle-time records.

Approximately 20.41% of valid sessions exceeded the project's 30-minute idle-time threshold.

The mean idle time was 29.30 minutes, while the median was 0.43 minutes. This substantial difference indicates a strongly right-skewed idle-time distribution, with some sessions having considerably longer idle periods.

## Limitations

- The 30-minute overstay threshold is project-defined.
- Invalid duration records are not classified.
- The median was calculated using BigQuery APPROX_QUANTILES and is approximate.
- These results describe the uploaded historical dataset, not all EV charging stations.
