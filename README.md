# Post-Charging Behaviour: Predicting Overstay and Idle Time at EV Charging Stations

## Project Overview
This project analyzes electric vehicle charging-session data to understand post-charging behaviour, predict idle time, and identify overstay sessions at EV charging stations.

## Objectives
- Analyze EV charging-session behaviour.
- Calculate post-charging idle time.
- Identify overstay sessions using a project-defined threshold of more than 30 minutes.
- Perform data cleaning, validation, and exploratory analysis.
- Train machine learning models for overstay classification and idle-time prediction.
- Perform distributed processing using Hadoop and PySpark.
- Analyze charging data using Google BigQuery and Spark SQL.
- Demonstrate structured streaming.
- Build interactive prediction applications using Gradio.
- Develop Power BI dashboards for project insights.

## Technologies
Python, Pandas, NumPy, scikit-learn, Jupyter, Hadoop HDFS, Apache Spark/PySpark, Google BigQuery, SQL, Gradio, and Power BI.

## Repository Structure
- `data/`: Raw, processed, and streaming datasets.
- `notebooks/`: Main analytical notebook(s).
- `src/`: Python implementation scripts.
- `sql/`: BigQuery and Spark SQL queries.
- `docs/`: Data dictionary and validation documentation.
- `figures/`: Analytical visualizations.
- `models/`: Trained machine-learning models.
- `reports/`: Evaluation results and analysis outputs.
- `evidence/`: Project screenshots, HDFS listing, and architecture diagram.
- `powerbi/`: Final Power BI dashboards.
- `final_report/`: Final project report.
- `presentation/`: Presentation slides and poster.
- `recordings/`: Project demonstration recordings.

## Methodology
Idle time is calculated as:

`Idle Minutes = Total Duration - Charging Duration`

An overstay session is defined in this project as a session with idle time greater than 30 minutes. This is a project-defined analytical threshold, not an official ChargePoint policy.

Financial electricity costs are estimates using a tariff proxy, not actual historical electricity bills or verified profit.

## Academic Submission
This repository is intended to contain the implementation, supporting data, technical evidence, and final academic deliverables. Replace the placeholder folders with the actual project files and remove files that are not part of the final submission.
