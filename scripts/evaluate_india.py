from pathlib import Path
from ultralytics import YOLO
from collections import Counter
import pandas as pd
import torch
import yaml
import json

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "RoadDamageAI_Final.pt"

DATASET = ROOT / "datasets" / "RDD_SPLIT"

CONFIG = ROOT / "config" / "data_final.yaml"

OUTPUT = ROOT / "reports" / "india_evaluation"

OUTPUT.mkdir(parents=True, exist_ok=True)


def main():

    print("===== INDIA-SPECIFIC MODEL EVALUATION =====")

    assert torch.cuda.is_available(), "GPU unavailable"
    assert MODEL.exists(), "Final model not found"

    image_dir = DATASET / "test" / "images"
    label_dir = DATASET / "test" / "labels"

    india_images = sorted([
        path for path in image_dir.iterdir()
        if path.name.lower().startswith("india_")
        and path.suffix.lower() in {
            ".jpg", ".jpeg", ".png"
        }
    ])

    print("India test images:", len(india_images))

    assert india_images, "No India images found"

    counts = Counter()
    background_images = 0

    for image in india_images:

        label = label_dir / f"{image.stem}.txt"

        assert label.exists(), f"Missing label: {label}"

        annotations = {
            tuple(map(float, line.split()))
            for line in label.read_text().splitlines()
            if line.strip()
        }

        if not annotations:
            background_images += 1

        for row in annotations:
            counts[int(row[0])] += 1

    print("Background images:", background_images)
    print("Total damage instances:", sum(counts.values()))

    # Create India-only image list
    image_list = OUTPUT / "india_test_images.txt"

    image_list.write_text(
        "\n".join(
            path.resolve().as_posix()
            for path in india_images
        ),
        encoding="utf-8"
    )

    # Reuse existing class names and paths
    with open(CONFIG) as file:
        config = yaml.safe_load(file)

    config["test"] = image_list.resolve().as_posix()

    india_yaml = ROOT / "config" / "data_india_test.yaml"

    with open(india_yaml, "w") as file:
        yaml.safe_dump(config, file, sort_keys=False)

    model = YOLO(str(MODEL))

    print("\n===== INDIA CLASS DISTRIBUTION =====")

    for cls, name in model.names.items():

        print(f"{name}: {counts[cls]} instances")

    results = model.val(

        data=str(india_yaml),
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
        save_json=False,

        project=str(ROOT / "runs"),
        name="RoadDamageAI_India_Test"
    )

    box = results.box

    overall = {
        "Images": len(india_images),
        "Damage Instances": sum(counts.values()),
        "Precision (%)": float(box.mp * 100),
        "Recall (%)": float(box.mr * 100),
        "mAP50 (%)": float(box.map50 * 100),
        "mAP75 (%)": float(box.map75 * 100),
        "mAP50-95 (%)": float(box.map * 100)
    }

    print("\n===== INDIA OVERALL RESULTS =====")

    for metric, value in overall.items():

        print(f"{metric}: {value:.2f}")

    rows = []

    for index, cls in enumerate(box.ap_class_index):

        cls = int(cls)

        precision = float(box.p[index])
        recall = float(box.r[index])

        f1 = (
            2 * precision * recall /
            (precision + recall)
            if precision + recall else 0
        )

        rows.append({

            "Class ID": cls,
            "Damage Type": model.names[cls],
            "Instances": counts[cls],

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

    df = pd.DataFrame(rows)

    print("\n===== INDIA CLASS-WISE RESULTS =====")

    print(df.round(2).to_string(index=False))

    df.to_csv(
        OUTPUT / "india_classwise_results.csv",
        index=False
    )

    pd.DataFrame([overall]).to_csv(
        OUTPUT / "india_overall_results.csv",
        index=False
    )

    global_results = {

        "Precision (%)": 64.92,
        "Recall (%)": 57.48,
        "mAP50 (%)": 61.19,
        "mAP50-95 (%)": 33.37
    }

    comparison = []

    for metric, global_value in global_results.items():

        comparison.append({

            "Metric": metric,
            "Global Test": global_value,
            "India Test": overall[metric],
            "Difference (pp)": (
                overall[metric] - global_value
            )
        })

    comparison_df = pd.DataFrame(comparison)

    print("\n===== GLOBAL VS INDIA TEST =====")

    print(
        comparison_df.round(2).to_string(index=False)
    )

    comparison_df.to_csv(
        OUTPUT / "global_vs_india.csv",
        index=False
    )

    summary = {
        "model": MODEL.name,
        "country": "India",
        "overall_metrics": overall,
        "classwise_metrics": rows,
        "results_directory": str(results.save_dir)
    }

    with open(
        OUTPUT / "india_summary.json", "w"
    ) as file:

        json.dump(summary, file, indent=4)

    print("\nReports saved:", OUTPUT)

    print(
        "\n===== INDIA EVALUATION COMPLETED ====="
    )


if __name__ == "__main__":
    main()