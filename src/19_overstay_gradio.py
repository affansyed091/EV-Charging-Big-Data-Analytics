from precharge_gradio_common import build_app, sample_input

demo, predict = build_app(
    "precharge_random_forest.joblib",
    "classification"
)

if __name__ == "__main__":
    if "--test" in __import__("sys").argv:
        row = sample_input().iloc[0]
        result = predict(
            row["Station Name"], row["Model Number"], row["Port Number"],
            row["Start_Hour"], row["Day_of_Week"], row["Month"],
            row["Is_Weekend"], row["Past_Session_Count"],
            row["Past_Average_Idle"], row["Past_Overstay_Rate"]
        )
        print("Overstay app test result:", result)
    else:
        demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
