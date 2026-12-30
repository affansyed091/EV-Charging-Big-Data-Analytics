#!/usr/bin/env bash

cd /workspaces/Final-Project || exit 1

section() {
    echo
    echo "======================================================"
    echo "$1"
    echo "======================================================"
}

show_csv() {
    FILE="$1"

    if [ -f "$FILE" ]; then
        echo
        echo "FILE: $FILE"
        python - "$FILE" <<'PY'
import sys
import pandas as pd

path = sys.argv[1]
try:
    df = pd.read_csv(path)
    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("Column names:", list(df.columns))
    print("\nFirst five rows:")
    print(df.head(5).to_string(index=False))
except Exception as e:
    print("Could not preview file:", e)
PY
    else
        echo "NOT FOUND: $FILE"
    fi
}

section "1. PROJECT AND ENVIRONMENT"

pwd
cat /etc/os-release | head -n 5
python --version
java -version 2>&1
javac -version 2>&1
hadoop version 2>&1 | head -n 4
python -c "import pyspark; print('PySpark:', pyspark.__version__)"

section "2. ORIGINAL DATASET"

ls -lh "data/raw/ChargePoint Data CY20Q4.csv"

section "3. PROJECT SOURCE SCRIPTS"

ls -lh src/

section "4. DATASET PROFILE REPORTS"

show_csv reports/missing_values.csv
show_csv reports/yearly_sessions.csv
show_csv reports/data_dictionary.csv

if [ -f reports/dataset_profile.txt ]; then
    echo
    echo "DATASET PROFILE TEXT"
    cat reports/dataset_profile.txt
fi

section "5. IDLE TIME AND OVERSTAY ANALYSIS"

show_csv reports/overstay_threshold_comparison.csv
show_csv reports/overstay_class_distribution.csv

if [ -f reports/preparation_summary.txt ]; then
    cat reports/preparation_summary.txt
fi

section "6. CLASSIFICATION AND REGRESSION RESULTS"

show_csv reports/classification_model_comparison.csv
show_csv reports/classification_confusion_matrices.csv
show_csv reports/regression_model_results.csv
show_csv reports/regression_prediction_sample.csv

section "7. MODEL DIAGNOSTICS"

show_csv reports/random_forest_feature_importance.csv
show_csv reports/regression_residuals.csv

section "8. FEATURE VALIDATION"

show_csv reports/feature_validation_classification.csv
show_csv reports/feature_validation_regression.csv

section "9. TEMPORAL VALIDATION"

show_csv reports/time_based_classification_results.csv
show_csv reports/time_based_regression_results.csv
show_csv reports/temporal_baseline_comparison.csv

section "10. GENERATED CHARTS"

if [ -d figures ]; then
    find figures -maxdepth 1 -type f -printf '%f\n'
    ls -lh figures/
else
    echo "Figures folder not found."
fi

section "11. HADOOP AND HDFS STATUS"

hdfs dfsadmin -report | head -n 25

section "12. HDFS INPUT DATASET"

hdfs dfs -ls -h /user/codespace/input/

section "13. SPARK TEST OUTPUT"

hdfs dfs -ls -h /user/codespace/spark-test-output/

section "14. PRIVACY PROCESSING OUTPUT"

hdfs dfs -ls -h /user/codespace/ev_project/

section "15. DATA QUALITY REPORT IN HDFS"

hdfs dfs -ls -h /user/codespace/ev_project/reports/data_quality/

section "16. PROTECTED DATASET IN HDFS"

hdfs dfs -ls -h /user/codespace/ev_project/processed/privacy_protected_sessions/

section "17. OVERSTAY REPORTS IN HDFS"

hdfs dfs -ls -h /user/codespace/ev_project/reports/overstay_class_distribution/

section "18. STATION AND PORT REPORTS IN HDFS"

hdfs dfs -ls -h /user/codespace/ev_project/reports/station_overstay_comparison/
hdfs dfs -ls -h /user/codespace/ev_project/reports/port_type_overstay_comparison/

section "19. GITHUB STATUS"

git status
git log -1 --oneline
git branch --show-current

section "20. EVIDENCE SNAPSHOT FINISHED"

echo "Inspection completed. No project data was intentionally modified."
