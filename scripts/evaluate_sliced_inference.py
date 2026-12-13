from pathlib import Path
from collections import defaultdict, Counter
from sahi import AutoDetectionModel
from sahi.predict import get_prediction, get_sliced_prediction
from PIL import Image
import pandas as pd
import random
import torch
import time

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "yolo11s_v3_best.pt"
DATASET = ROOT / "datasets" / "RDD_SPLIT" / "val"

OUTPUT = ROOT / "reports" / "sliced_evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)

SAMPLE_SIZE = 100
CONFIDENCE = 0.25
IOU_THRESHOLD = 0.50

random.seed(42)


def calculate_iou(a, b):

    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    intersection = (
        max(0, x2 - x1) *
        max(0, y2 - y1)
    )

    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])

    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0


def load_ground_truth(image_path):

    with Image.open(image_path) as img:
        W, H = img.size

    label_path = (
        DATASET / "labels" /
        f"{image_path.stem}.txt"
    )

    annotations = []

    for line in set(label_path.read_text().splitlines()):

        if not line.strip():
            continue

        cls, x, y, w, h = map(float, line.split())

        box = [
            (x - w / 2) * W,
            (y - h / 2) * H,
            (x + w / 2) * W,
            (y + h / 2) * H
        ]

        annotations.append((int(cls), box))

    return annotations


def evaluate_predictions(predictions, ground_truth):

    stats = defaultdict(Counter)

    matched = set()

    predictions = sorted(
        predictions,
        key=lambda p: p.score.value,
        reverse=True
    )

    for prediction in predictions:

        cls = int(prediction.category.id)
        box = prediction.bbox.to_xyxy()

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

        if (
            best_index >= 0
            and best_iou >= IOU_THRESHOLD
        ):
            stats[cls]["TP"] += 1
            matched.add(best_index)

        else:
            stats[cls]["FP"] += 1

    for index, (cls, _) in enumerate(ground_truth):

        if index not in matched:
            stats[cls]["FN"] += 1

    return stats


def calculate_metrics(stats):

    tp = stats["TP"]
    fp = stats["FP"]
    fn = stats["FN"]

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * precision * recall /
        (precision + recall)
        if precision + recall else 0
    )

    return {
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "Precision (%)": precision * 100,
        "Recall (%)": recall * 100,
        "F1 (%)": f1 * 100
    }


def main():

    print("===== QUANTITATIVE SAHI EVALUATION =====")

    assert torch.cuda.is_available(), "GPU unavailable"
    assert MODEL.exists(), "Model not found"

    model = AutoDetectionModel.from_pretrained(
        model_type="ultralytics",
        model_path=str(MODEL),
        confidence_threshold=CONFIDENCE,
        device="cuda:0",
        image_size=640
    )

    candidates = []

    for path in sorted((DATASET / "images").iterdir()):

        if path.suffix.lower() not in {
            ".jpg", ".jpeg", ".png"
        }:
            continue

        with Image.open(path) as img:

            if max(img.size) >= 1500:
                candidates.append(path)

    samples = random.sample(
        candidates,
        min(SAMPLE_SIZE, len(candidates))
    )

    assert samples, "No suitable images found"

    normal_stats = defaultdict(Counter)
    sliced_stats = defaultdict(Counter)

    normal_times = []
    sliced_times = []

    # Warm up both prediction methods
    get_prediction(str(samples[0]), model)

    get_sliced_prediction(
        str(samples[0]),
        model,
        slice_height=640,
        slice_width=640,
        overlap_height_ratio=0.2,
        overlap_width_ratio=0.2,
        perform_standard_pred=True,
        postprocess_type="GREEDYNMM",
        postprocess_match_metric="IOS",
        postprocess_match_threshold=0.5,
        verbose=0
    )

    torch.cuda.synchronize()

    for index, image_path in enumerate(samples, 1):

        ground_truth = load_ground_truth(image_path)

        torch.cuda.synchronize()
        start = time.perf_counter()

        normal = get_prediction(
            str(image_path), model
        )

        torch.cuda.synchronize()

        normal_times.append(
            time.perf_counter() - start
        )

        start = time.perf_counter()

        sliced = get_sliced_prediction(
            str(image_path),
            model,
            slice_height=640,
            slice_width=640,
            overlap_height_ratio=0.2,
            overlap_width_ratio=0.2,
            perform_standard_pred=True,
            postprocess_type="GREEDYNMM",
            postprocess_match_metric="IOS",
            postprocess_match_threshold=0.5,
            verbose=0
        )

        torch.cuda.synchronize()

        sliced_times.append(
            time.perf_counter() - start
        )

        normal_result = evaluate_predictions(
            normal.object_prediction_list,
            ground_truth
        )

        sliced_result = evaluate_predictions(
            sliced.object_prediction_list,
            ground_truth
        )

        for cls, counts in normal_result.items():
            normal_stats[cls].update(counts)

        for cls, counts in sliced_result.items():
            sliced_stats[cls].update(counts)

        print(
            f"Processed {index}/{len(samples)}: "
            f"{image_path.name}"
        )

    rows = []

    for method, stats, times in [
        ("Normal", normal_stats, normal_times),
        ("SAHI", sliced_stats, sliced_times)
    ]:

        total = Counter()

        for counts in stats.values():
            total.update(counts)

        rows.append({
            "Method": method,
            "Class": "Overall",
            **calculate_metrics(total),
            "Time (s/image)": sum(times) / len(times)
        })

        for cls in range(5):

            rows.append({
                "Method": method,
                "Class": f"Class_{cls}",
                **calculate_metrics(stats[cls])
            })

    df = pd.DataFrame(rows)

    print("\n===== FINAL RESULTS =====")
    print(df.round(3).to_string(index=False))

    df.to_csv(
        OUTPUT / "sliced_comparison.csv",
        index=False
    )

    print("\nReports saved:", OUTPUT)


if __name__ == "__main__":
    main()