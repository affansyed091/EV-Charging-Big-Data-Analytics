from pathlib import Path
import sys
import joblib
import pandas as pd
import gradio as gr

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/ev_charging_model_data.csv"

FEATURES = [
    "Station Name", "Model Number", "Port Number",
    "Start_Hour", "Day_of_Week", "Month", "Is_Weekend",
    "Past_Session_Count", "Past_Average_Idle", "Past_Overstay_Rate"
]

stations = sorted(
    pd.read_csv(DATA, usecols=["Station Name"])["Station Name"]
    .dropna().astype(str).unique().tolist()
)

def sample_input():
    return pd.DataFrame([{
        "Station Name": stations[0] if stations else "Unknown",
        "Model Number": "Unknown",
        "Port Number": "1",
        "Start_Hour": 12,
        "Day_of_Week": 1,
        "Month": 6,
        "Is_Weekend": 0,
        "Past_Session_Count": 0,
        "Past_Average_Idle": 0,
        "Past_Overstay_Rate": 0
    }], columns=FEATURES)

def build_app(model_file, mode):
    model_path = ROOT / "models" / model_file
    model = joblib.load(model_path)

    def predict(station, model_number, port_number, hour, weekday,
                month, weekend, past_count, past_idle, past_rate):
        row = pd.DataFrame([{
            "Station Name": station,
            "Model Number": model_number or "Unknown",
            "Port Number": str(port_number),
            "Start_Hour": hour,
            "Day_of_Week": weekday,
            "Month": month,
            "Is_Weekend": weekend,
            "Past_Session_Count": past_count,
            "Past_Average_Idle": past_idle,
            "Past_Overstay_Rate": past_rate
        }], columns=FEATURES)

        if mode == "classification":
            probability = float(model.predict_proba(row)[0, 1])
            label = "Overstay predicted" if probability >= 0.5 else "No overstay predicted"
            return label, round(probability * 100, 2)
        prediction = max(0.0, float(model.predict(row)[0]))
        return round(prediction, 2)

    with gr.Blocks(title="EV Charging Behaviour Prediction") as demo:
        gr.Markdown("# EV Charging Behaviour Prediction")
        gr.Markdown(
            "Predictions use pre-charge features and the saved trained model. "
            "Historical behaviour inputs must represent information available "
            "before the current charging session."
        )
        with gr.Row():
            station = gr.Dropdown(
                choices=stations,
                value=stations[0] if stations else None,
                label="Charging station"
            )
            model_number = gr.Textbox(value="Unknown", label="Charger model number")
            port_number = gr.Textbox(value="1", label="Port number")
        with gr.Row():
            hour = gr.Slider(0, 23, value=12, step=1, label="Start hour")
            weekday = gr.Slider(0, 6, value=1, step=1, label="Day of week (0=Monday)")
            month = gr.Slider(1, 12, value=6, step=1, label="Month")
            weekend = gr.Radio([0, 1], value=0, label="Weekend? (0=No, 1=Yes)")
        gr.Markdown("### Previous customer behaviour")
        with gr.Row():
            past_count = gr.Number(value=0, label="Previous session count")
            past_idle = gr.Number(value=0, label="Previous average idle (minutes)")
            past_rate = gr.Slider(0, 1, value=0, step=0.01, label="Previous overstay rate (0–1)")

        run = gr.Button("Predict", variant="primary")

        if mode == "classification":
            prediction = gr.Textbox(label="Prediction")
            probability = gr.Number(label="Overstay probability (%)")
            run.click(
                predict,
                [station, model_number, port_number, hour, weekday, month,
                 weekend, past_count, past_idle, past_rate],
                [prediction, probability]
            )
        else:
            prediction = gr.Number(label="Predicted idle time (minutes)")
            run.click(
                predict,
                [station, model_number, port_number, hour, weekday, month,
                 weekend, past_count, past_idle, past_rate],
                prediction
            )

    return demo, predict

if __name__ == "__main__":
    raise SystemExit("Run one of the dedicated app scripts instead.")
