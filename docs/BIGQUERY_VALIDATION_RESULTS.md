# BigQuery Validation Results

## Project
Post-Charging Behaviour: Predicting Overstay and Idle Time at Electric Vehicle Charging Stations

## BigQuery Source
- Project: final-project-519213
- Dataset: ev_charging_project
- Table: charging_sessions
- Full table: final-project-519213.ev_charging_project.charging_sessions

## Dataset Validation

| Metric | Result |
|---|---:|
| Total sessions | 259415 |
| Parsed start dates | 259415 |
| Parsed end dates | 259415 |
| Invalid start dates | 0 |
| Invalid end dates | 0 |
| Distinct stations | 47 |
| Earliest session (UTC) | 2011-07-30 03:17:00 |
| Latest session (UTC) | 2021-01-01 02:19:00 |

## Idle-Time and Overstay Analysis

| Metric | Result |
|---|---:|
| Total sessions | 259415 |
| Valid idle-time sessions | 259370 |
| Invalid idle-time sessions | 45 |
| Overstay sessions | 52929 |
| Non-overstay sessions | 206441 |
| Average idle time (minutes) | 29.30 |
| Median idle time (minutes) | 0.43 |

## Methodology

Idle time is calculated as:

Idle Minutes = Total Duration - Charging Duration

The project defines an overstay as an idle period greater than 30 minutes.

Invalid idle-time records are excluded from overstay classification.

The source date fields contain dates in M/D/YYYY HH:MM format and some Excel serial date values. Both formats were successfully parsed.

The source timezone includes PDT and PST. Timestamp conversion uses America/Los_Angeles.

## Limitations

- The 30-minute overstay threshold is a project-defined analytical threshold, not an official ChargePoint policy.
- The 45 invalid idle-time records are retained but excluded from valid idle-time classification.
- Date validation confirms successful parsing; it does not independently establish the accuracy of every original source record.
