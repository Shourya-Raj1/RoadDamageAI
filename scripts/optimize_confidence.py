from pathlib import Path
from collections import defaultdict, Counter
from ultralytics import YOLO
import numpy as np
import pandas as pd
import torch
import json

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "yolo11s_v3_best.pt"

DATASET = ROOT / "datasets" / "RDD_SPLIT" / "val"

OUTPUT = ROOT / "reports" / "confidence_optimization"
OUTPUT.mkdir(parents=True, exist_ok=True)

THRESHOLDS = np.round(
    np.arange(0.05, 1.0, 0.05), 2
)

IOU_THRESHOLD = 0.50


def calculate_iou(a, b):

    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    intersection = (
        max(0, x2 - x1) *
        max(0, y2 - y1)
    )

    area_a = (
        max(0, a[2] - a[0]) *
        max(0, a[3] - a[1])
    )

    area_b = (
        max(0, b[2] - b[0]) *
        max(0, b[3] - b[1])
    )

    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0


def load_ground_truth(path, width, height):

    label = (
        DATASET / "labels" /
        f"{Path(path).stem}.txt"
    )

    rows = set()

    for line in label.read_text().splitlines():

        if line.strip():
            rows.add(tuple(map(float, line.split())))

    annotations = []

    for cls, x, y, w, h in rows:

        annotations.append((
            int(cls),
            [
                (x - w / 2) * width,
                (y - h / 2) * height,
                (x + w / 2) * width,
                (y + h / 2) * height
            ]
        ))

    return annotations


def metrics(tp, fp, fn):

    precision = tp / (tp + fp) if tp + fp else 0

    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * precision * recall /
        (precision + recall)
        if precision + recall else 0
    )

    return precision, recall, f1


def main():

    print("===== CONFIDENCE OPTIMIZATION =====")

    assert torch.cuda.is_available(), "GPU unavailable"
    assert MODEL.exists(), "Model not found"

    model = YOLO(str(MODEL))

    records = defaultdict(list)
    ground_truth_counts = Counter()

    results = model.predict(
        source=str(DATASET / "images"),
        imgsz=640,
        conf=0.05,
        iou=0.7,
        device=0,
        batch=4,
        rect=False,
        max_det=300,
        agnostic_nms=False,
        stream=True,
        verbose=False,
        save=False
    )

    processed = 0

    for result in results:

        height, width = result.orig_shape

        ground_truth = load_ground_truth(
            result.path, width, height
        )

        for cls, _ in ground_truth:
            ground_truth_counts[cls] += 1

        matched = set()

        predictions = (
            result.boxes.data.cpu().numpy()
        )

        predictions = sorted(
            predictions,
            key=lambda p: p[4],
            reverse=True
        )

        for prediction in predictions:

            box = prediction[:4]
            confidence = float(prediction[4])
            cls = int(prediction[5])

            best_iou = 0
            best_index = -1

            for index, (gt_cls, gt_box) in enumerate(
                ground_truth
            ):

                if index in matched or cls != gt_cls:
                    continue

                iou = calculate_iou(box, gt_box)

                if iou > best_iou:
                    best_iou = iou
                    best_index = index

            correct = (
                best_index >= 0
                and best_iou >= IOU_THRESHOLD
            )

            if correct:
                matched.add(best_index)

            records[cls].append(
                (confidence, int(correct))
            )

        processed += 1

        if processed % 100 == 0:
            print("Processed images:", processed)

    print("\nImages processed:", processed)
    print("\nEvaluating confidence thresholds...")

    rows = []

    for cls in range(5):

        for threshold in THRESHOLDS:

            accepted = [
                correct
                for conf, correct in records[cls]
                if conf >= threshold
            ]

            tp = sum(accepted)
            fp = len(accepted) - tp
            fn = ground_truth_counts[cls] - tp

            precision, recall, f1 = metrics(
                tp, fp, fn
            )

            rows.append({
                "Class": cls,
                "Confidence": float(threshold),
                "TP": tp,
                "FP": fp,
                "FN": fn,
                "Precision (%)": precision * 100,
                "Recall (%)": recall * 100,
                "F1 (%)": f1 * 100
            })

    df = pd.DataFrame(rows)

    baseline = df[
        np.isclose(df["Confidence"], 0.25)
    ].copy()

    best = (
        df.sort_values(
            ["Class", "F1 (%)", "Precision (%)"],
            ascending=[True, False, False]
        )
        .groupby("Class")
        .head(1)
        .reset_index(drop=True)
    )

    print("\n===== DEFAULT CONFIDENCE 0.25 =====")
    print(baseline.round(3).to_string(index=False))

    print("\n===== OPTIMIZED CLASS THRESHOLDS =====")
    print(best.round(3).to_string(index=False))

    comparison = []

    for name, table in [
        ("Default", baseline),
        ("Optimized", best)
    ]:

        tp = int(table["TP"].sum())
        fp = int(table["FP"].sum())
        fn = int(table["FN"].sum())

        p, r, f1 = metrics(tp, fp, fn)

        comparison.append({
            "Method": name,
            "TP": tp,
            "FP": fp,
            "FN": fn,
            "Precision (%)": p * 100,
            "Recall (%)": r * 100,
            "F1 (%)": f1 * 100
        })

    comparison = pd.DataFrame(comparison)

    print("\n===== OVERALL COMPARISON =====")
    print(comparison.round(3).to_string(index=False))

    thresholds = {
        str(int(row["Class"])): float(row["Confidence"])
        for _, row in best.iterrows()
    }

    df.to_csv(
        OUTPUT / "all_thresholds.csv",
        index=False
    )

    best.to_csv(
        OUTPUT / "best_thresholds.csv",
        index=False
    )

    comparison.to_csv(
        OUTPUT / "overall_comparison.csv",
        index=False
    )

    with open(
        OUTPUT / "confidence_config.json", "w"
    ) as file:

        json.dump(thresholds, file, indent=4)

    print("\n===== RECOMMENDED CONFIGURATION =====")
    print(json.dumps(thresholds, indent=4))

    print("\nReports saved:", OUTPUT)
    print("\n===== OPTIMIZATION COMPLETED =====")


if __name__ == "__main__":
    main()