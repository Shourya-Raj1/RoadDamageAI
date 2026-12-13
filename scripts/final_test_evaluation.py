from pathlib import Path
from ultralytics import YOLO
import pandas as pd
import torch
import json

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "RoadDamageAI_Final.pt"
DATA = ROOT / "config" / "data_final.yaml"

OUTPUT = ROOT / "reports" / "final_test_evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)


def main():

    print("===== ROADDAMAGEAI FINAL TEST EVALUATION =====")

    assert torch.cuda.is_available(), "GPU unavailable"
    assert MODEL.exists(), "Final model not found"
    assert DATA.exists(), "Final YAML not found"

    print("GPU:", torch.cuda.get_device_name(0))
    print("Model:", MODEL)
    print("Evaluation split: TEST")

    model = YOLO(str(MODEL))

    # Evaluate on the held-out test split
    results = model.val(

        data=str(DATA),
        split="test",

        imgsz=640,
        batch=4,
        device=0,
        workers=2,

        conf=0.001,
        iou=0.7,
        max_det=300,

        augment=False,
        plots=True,
        save_json=True,

        project=str(ROOT / "runs"),
        name="RoadDamageAI_Final_Test"
    )

    box = results.box

    overall = {
        "Precision (%)": float(box.mp * 100),
        "Recall (%)": float(box.mr * 100),
        "mAP50 (%)": float(box.map50 * 100),
        "mAP75 (%)": float(box.map75 * 100),
        "mAP50-95 (%)": float(box.map * 100)
    }

    print("\n===== OVERALL TEST RESULTS =====")

    for name, value in overall.items():
        print(f"{name}: {value:.2f}")

    rows = []

    for index, class_id in enumerate(
        box.ap_class_index
    ):

        class_id = int(class_id)

        precision = float(box.p[index])
        recall = float(box.r[index])

        f1 = (
            2 * precision * recall /
            (precision + recall)
            if precision + recall else 0
        )

        rows.append({
            "Class ID": class_id,
            "Damage Type": model.names[class_id],
            "Precision (%)": precision * 100,
            "Recall (%)": recall * 100,
            "F1 (%)": f1 * 100,
            "mAP50 (%)": float(
                box.ap50[index] * 100
            ),
            "mAP50-95 (%)": float(
                box.ap[index] * 100
            )
        })

    class_report = pd.DataFrame(rows)

    print("\n===== CLASS-WISE TEST RESULTS =====")

    print(
        class_report.round(2).to_string(index=False)
    )

    class_report.to_csv(
        OUTPUT / "classwise_test_results.csv",
        index=False
    )

    pd.DataFrame([overall]).to_csv(
        OUTPUT / "overall_test_results.csv",
        index=False
    )

    # Compare with previous validation results
    validation = {
        "Precision (%)": 64.51,
        "Recall (%)": 57.28,
        "mAP50 (%)": 61.22,
        "mAP50-95 (%)": 33.65
    }

    comparison = []

    for metric, value in validation.items():

        comparison.append({
            "Metric": metric,
            "Validation": value,
            "Test": overall[metric],
            "Difference (pp)": (
                overall[metric] - value
            )
        })

    comparison_df = pd.DataFrame(comparison)

    print("\n===== VALIDATION VS TEST =====")

    print(
        comparison_df.round(2).to_string(index=False)
    )

    comparison_df.to_csv(
        OUTPUT / "validation_vs_test.csv",
        index=False
    )

    summary = {
        "model": MODEL.name,
        "architecture": "YOLO11s",
        "evaluation_split": "test",
        "image_size": 640,
        "metrics": overall,
        "classwise_metrics": rows,
        "speed_ms_per_image": {
            key: float(value)
            for key, value in results.speed.items()
        },
        "results_directory": str(results.save_dir)
    }

    with open(
        OUTPUT / "test_summary.json", "w"
    ) as file:

        json.dump(summary, file, indent=4)

    print("\n===== INFERENCE SPEED =====")

    for key, value in results.speed.items():

        print(f"{key}: {value:.3f} ms")

    print("\nReports saved:", OUTPUT)
    print("Plots saved:", results.save_dir)

    print("\n===== FINAL TEST EVALUATION COMPLETED =====")


if __name__ == "__main__":
    main()