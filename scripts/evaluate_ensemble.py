from pathlib import Path
from ultralytics import YOLO
from ensemble_boxes import weighted_boxes_fusion
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from contextlib import redirect_stdout

import numpy as np
import pandas as pd
import torch
import cv2
import json
import gc
import io


# ==========================================
# PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "datasets" / "RDD_SPLIT"

OUTPUT = ROOT / "reports" / "ensemble_evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)

MODEL26 = (
    ROOT / "models" / "external" /
    "yolo26s_distilled.pt"
)

MODEL11 = (
    ROOT / "models" / "RoadDamageAI_Final.pt"
)

IMAGE_SIZE = 640
BATCH_SIZE = 4
MIN_CONFIDENCE = 0.001

CLASSES = {
    0: "Longitudinal Crack",
    1: "Transverse Crack",
    2: "Alligator Crack",
    3: "Pothole"
}

GT_MAPPING = {
    0: 0,
    1: 1,
    2: 2,
    4: 3
}

MODEL26_MAPPING = {
    0: 0,
    1: 1,
    2: 2,
    3: 3
}

MODEL11_MAPPING = {
    0: 0,
    1: 1,
    2: 2,
    4: 3
}


# ==========================================
# GPU MEMORY CLEANUP
# ==========================================

def clear_gpu():

    gc.collect()

    if torch.cuda.is_available():
        torch.cuda.empty_cache()


# ==========================================
# LOAD VALIDATION DATASET
# ==========================================

def prepare_ground_truth():

    image_dir = DATASET / "val" / "images"
    label_dir = DATASET / "val" / "labels"

    images = sorted([
        path for path in image_dir.iterdir()

        if path.name.lower().startswith("india_")

        and path.suffix.lower() in {
            ".jpg", ".jpeg", ".png"
        }
    ])

    if not images:
        raise RuntimeError(
            "No India validation images found"
        )

    coco_images = []
    annotations = []
    metadata = {}

    annotation_id = 1

    for image_id, path in enumerate(images, 1):

        image = cv2.imread(str(path))

        if image is None:
            raise RuntimeError(
                f"Cannot read {path}"
            )

        height, width = image.shape[:2]

        metadata[path.name] = {
            "id": image_id,
            "width": width,
            "height": height
        }

        coco_images.append({
            "id": image_id,
            "file_name": path.name,
            "width": width,
            "height": height
        })

        label_path = label_dir / f"{path.stem}.txt"

        if not label_path.exists():
            raise FileNotFoundError(label_path)

        rows = set()

        for line in label_path.read_text().splitlines():

            if not line.strip():
                continue

            try:
                row = tuple(map(float, line.split()))

                if len(row) == 5:
                    rows.add(row)

            except ValueError:
                continue

        for row in sorted(rows):

            cls, x, y, w, h = row

            if cls not in GT_MAPPING:
                continue

            x1 = max(0, (x - w / 2) * width)
            y1 = max(0, (y - h / 2) * height)

            x2 = min(width, (x + w / 2) * width)
            y2 = min(height, (y + h / 2) * height)

            bw = x2 - x1
            bh = y2 - y1

            if bw <= 0 or bh <= 0:
                continue

            annotations.append({
                "id": annotation_id,
                "image_id": image_id,

                "category_id": (
                    GT_MAPPING[int(cls)] + 1
                ),

                "bbox": [x1, y1, bw, bh],
                "area": bw * bh,
                "iscrowd": 0
            })

            annotation_id += 1

        del image

    coco = COCO()

    coco.dataset = {
        "info": {
            "description": "India validation dataset"
        },

        "licenses": [],

        "images": coco_images,

        "annotations": annotations,

        "categories": [
            {
                "id": cls + 1,
                "name": name
            }

            for cls, name in CLASSES.items()
        ]
    }

    coco.createIndex()

    print("Validation images:", len(images))
    print("Damage instances:", len(annotations))

    return images, metadata, coco


# ==========================================
# SAFE BATCH INFERENCE
# ==========================================

def run_batch(model, batch_images, mapping):

    results = model.predict(

        source=[
            str(path)
            for path in batch_images
        ],

        imgsz=IMAGE_SIZE,

        batch=len(batch_images),

        device=0,

        half=True,

        conf=MIN_CONFIDENCE,

        iou=0.7,

        max_det=300,

        rect=False,

        classes=list(mapping.keys()),

        stream=False,

        verbose=False
    )

    batch_predictions = {}

    for result in results:

        boxes = []
        scores = []
        labels = []

        xyxy = (
            result.boxes.xyxyn
            .float().cpu().numpy()
        )

        confidences = (
            result.boxes.conf
            .float().cpu().numpy()
        )

        class_ids = (
            result.boxes.cls
            .cpu().numpy().astype(int)
        )

        for box, score, cls in zip(
            xyxy,
            confidences,
            class_ids
        ):

            if cls not in mapping:
                continue

            box = np.clip(box, 0, 1)

            if (
                box[2] <= box[0]
                or box[3] <= box[1]
            ):
                continue

            boxes.append(box.tolist())

            scores.append(float(score))

            labels.append(mapping[cls])

        batch_predictions[
            Path(result.path).name
        ] = {
            "boxes": boxes,
            "scores": scores,
            "labels": labels
        }

    return batch_predictions


# ==========================================
# GENERATE MODEL PREDICTIONS
# ==========================================

def predict_model(path, images, mapping, name):

    print(f"\n===== INFERENCE: {name} =====")

    clear_gpu()

    model = YOLO(str(path))

    predictions = {}

    safe_batch = BATCH_SIZE

    total = len(images)
    processed = 0

    print("Total images:", total)
    print("Initial batch size:", safe_batch)
    print("FP16 inference: Enabled")

    while processed < total:

        batch_images = images[
            processed:processed + safe_batch
        ]

        memory_error = False

        try:

            batch_predictions = run_batch(
                model,
                batch_images,
                mapping
            )

        except torch.cuda.OutOfMemoryError:

            memory_error = True

        if memory_error:

            print(
                f"\nCUDA memory error at "
                f"batch size {safe_batch}"
            )

            # Release predictor and model state
            del model

            clear_gpu()

            if safe_batch == 1:

                raise RuntimeError(
                    "GPU memory insufficient even "
                    "at batch size 1. Close other "
                    "GPU applications and retry."
                )

            safe_batch = max(
                1,
                safe_batch // 2
            )

            print(
                "Retrying with batch size:",
                safe_batch
            )

            model = YOLO(str(path))

            # Retry the same images
            continue

        if len(batch_predictions) != len(batch_images):

            raise RuntimeError(
                "Incomplete batch prediction"
            )

        predictions.update(batch_predictions)

        processed += len(batch_images)

        if (
            processed % 100 == 0
            or processed == total
        ):

            print(
                f"Processed: {processed}/{total}"
            )

    if len(predictions) != total:

        raise RuntimeError(
            "Incomplete inference results"
        )

    del model

    clear_gpu()

    print(f"\n{name} inference completed")

    print(
        "Images processed:",
        len(predictions)
    )

    return predictions


# ==========================================
# WEIGHTED BOXES FUSION
# ==========================================

def fuse_predictions(pred26, pred11, weights):

    fused = {}

    total = len(pred26)

    for index, name in enumerate(pred26, 1):

        first = pred26[name]
        second = pred11[name]

        boxes, scores, labels = weighted_boxes_fusion(

            [
                first["boxes"],
                second["boxes"]
            ],

            [
                first["scores"],
                second["scores"]
            ],

            [
                first["labels"],
                second["labels"]
            ],

            weights=weights,

            iou_thr=0.55,

            skip_box_thr=MIN_CONFIDENCE,

            conf_type="avg"
        )

        fused[name] = {
            "boxes": boxes.tolist(),
            "scores": scores.tolist(),
            "labels": labels.astype(int).tolist()
        }

        if index % 200 == 0 or index == total:

            print(
                f"Fusion processed: {index}/{total}"
            )

    return fused


# ==========================================
# CONVERT PREDICTIONS TO COCO FORMAT
# ==========================================

def to_coco(predictions, metadata):

    detections = []

    for name, pred in predictions.items():

        info = metadata[name]

        width = info["width"]
        height = info["height"]

        for box, score, cls in zip(
            pred["boxes"],
            pred["scores"],
            pred["labels"]
        ):

            x1, y1, x2, y2 = box

            detections.append({
                "image_id": info["id"],

                "category_id": int(cls) + 1,

                "bbox": [
                    x1 * width,
                    y1 * height,
                    (x2 - x1) * width,
                    (y2 - y1) * height
                ],

                "score": float(score)
            })

    return detections


# ==========================================
# STANDARD MAP EVALUATION
# ==========================================

def evaluate_map(name, predictions, metadata, coco):

    detections = to_coco(
        predictions,
        metadata
    )

    if not detections:

        raise RuntimeError(
            f"No detections: {name}"
        )

    with redirect_stdout(io.StringIO()):

        result = coco.loadRes(detections)

        evaluator = COCOeval(
            coco,
            result,
            "bbox"
        )

        evaluator.params.maxDets = [
            1, 10, 100
        ]

        evaluator.evaluate()

        evaluator.accumulate()

        evaluator.summarize()

    row = {
        "Configuration": name,

        "mAP50 (%)": float(
            evaluator.stats[1] * 100
        ),

        "mAP50-95 (%)": float(
            evaluator.stats[0] * 100
        )
    }

    precision = evaluator.eval["precision"]

    for index, damage in CLASSES.items():

        values = precision[
            0, :, index, 0, -1
        ]

        values = values[values > -1]

        row[f"{damage} AP50 (%)"] = (

            float(values.mean() * 100)

            if len(values)

            else 0.0
        )

    print(f"\n===== {name} =====")

    for key, value in row.items():

        if isinstance(value, float):

            print(f"{key}: {value:.2f}")

    return row


# ==========================================
# BOUNDING BOX IOU
# ==========================================

def calculate_iou(box, boxes):

    if len(boxes) == 0:

        return np.array([])

    x1 = np.maximum(
        box[0], boxes[:, 0]
    )

    y1 = np.maximum(
        box[1], boxes[:, 1]
    )

    x2 = np.minimum(
        box[2], boxes[:, 2]
    )

    y2 = np.minimum(
        box[3], boxes[:, 3]
    )

    intersection = (
        np.maximum(0, x2 - x1) *
        np.maximum(0, y2 - y1)
    )

    area1 = (
        (box[2] - box[0]) *
        (box[3] - box[1])
    )

    area2 = (
        (boxes[:, 2] - boxes[:, 0]) *
        (boxes[:, 3] - boxes[:, 1])
    )

    union = (
        area1 + area2 - intersection
    )

    return (
        intersection /
        np.maximum(union, 1e-9)
    )


# ==========================================
# CONFIDENCE THRESHOLD OPTIMIZATION
# ==========================================

def optimize_thresholds(
    predictions,
    metadata,
    coco
):

    print(
        "\n===== CONFIDENCE OPTIMIZATION ====="
    )

    thresholds = [
        i / 100
        for i in range(5, 100, 5)
    ]

    ground_truth = {}

    for ann in coco.dataset["annotations"]:

        key = (
            ann["image_id"],
            ann["category_id"] - 1
        )

        x, y, w, h = ann["bbox"]

        ground_truth.setdefault(
            key, []
        ).append([
            x,
            y,
            x + w,
            y + h
        ])

    optimized = {}
    all_rows = []
    selected_rows = []

    for cls, name in CLASSES.items():

        class_predictions = []

        total_gt = sum(
            len(boxes)

            for key, boxes
            in ground_truth.items()

            if key[1] == cls
        )

        for filename, pred in predictions.items():

            info = metadata[filename]

            for box, score, label in zip(
                pred["boxes"],
                pred["scores"],
                pred["labels"]
            ):

                if label != cls:
                    continue

                x1, y1, x2, y2 = box

                absolute_box = [
                    x1 * info["width"],
                    y1 * info["height"],
                    x2 * info["width"],
                    y2 * info["height"]
                ]

                class_predictions.append((
                    info["id"],
                    score,
                    absolute_box
                ))

        class_predictions.sort(
            key=lambda row: row[1],
            reverse=True
        )

        matched = {}

        scores = []
        true_positives = []

        for image_id, score, box in class_predictions:

            key = (
                image_id,
                cls
            )

            gt = np.asarray(

                ground_truth.get(key, []),

                dtype=float

            ).reshape(-1, 4)

            used = matched.setdefault(
                key, set()
            )

            ious = calculate_iou(
                np.asarray(box),
                gt
            )

            for used_index in used:

                ious[used_index] = -1

            tp = 0

            if len(ious):

                best = int(
                    np.argmax(ious)
                )

                if ious[best] >= 0.5:

                    used.add(best)

                    tp = 1

            scores.append(score)

            true_positives.append(tp)

        scores = np.asarray(scores)

        true_positives = np.asarray(
            true_positives
        )

        class_rows = []

        for threshold in thresholds:

            keep = scores >= threshold

            tp = int(
                true_positives[keep].sum()
            )

            fp = int(keep.sum()) - tp

            fn = total_gt - tp

            precision = (

                tp / (tp + fp)

                if tp + fp

                else 0
            )

            recall = (

                tp / (tp + fn)

                if tp + fn

                else 0
            )

            f1 = (

                2 * precision * recall /
                (precision + recall)

                if precision + recall

                else 0
            )

            row = {
                "Class": name,

                "Threshold": round(
                    float(threshold), 2
                ),

                "TP": tp,

                "FP": fp,

                "FN": fn,

                "Precision (%)": precision * 100,

                "Recall (%)": recall * 100,

                "F1 (%)": f1 * 100
            }

            class_rows.append(row)

            all_rows.append(row)

        best = max(

            class_rows,

            key=lambda row: row["F1 (%)"]
        )

        optimized[str(cls)] = best["Threshold"]

        selected_rows.append(best)

        print(
            f"\n{name}:"
        )

        print(
            f"Confidence: "
            f"{best['Threshold']:.2f}"
        )

        print(
            f"Precision: "
            f"{best['Precision (%)']:.2f}%"
        )

        print(
            f"Recall: "
            f"{best['Recall (%)']:.2f}%"
        )

        print(
            f"F1: "
            f"{best['F1 (%)']:.2f}%"
        )

        print(
            f"TP={best['TP']}, "
            f"FP={best['FP']}, "
            f"FN={best['FN']}"
        )

    pd.DataFrame(all_rows).to_csv(

        OUTPUT / "confidence_sweep.csv",

        index=False
    )

    pd.DataFrame(selected_rows).to_csv(

        OUTPUT / "optimized_class_metrics.csv",

        index=False
    )

    with open(

        OUTPUT / "confidence_config.json",

        "w"

    ) as file:

        json.dump(
            optimized,
            file,
            indent=4
        )

    return optimized


# ==========================================
# MAIN PROCESS
# ==========================================

def main():

    print(
        "===== ROADDAMAGEAI ENSEMBLE EVALUATION ====="
    )

    if not torch.cuda.is_available():

        raise RuntimeError(
            "CUDA GPU unavailable"
        )

    if not MODEL26.exists():

        raise FileNotFoundError(MODEL26)

    if not MODEL11.exists():

        raise FileNotFoundError(MODEL11)

    print(
        "GPU:",
        torch.cuda.get_device_name(0)
    )

    gpu_memory = (
        torch.cuda.get_device_properties(0)
        .total_memory / 1024**3
    )

    print(
        "GPU memory:",
        round(gpu_memory, 2),
        "GB"
    )

    print("Training required: NO")

    print("Image size:", IMAGE_SIZE)

    clear_gpu()

    # Prepare original annotations
    images, metadata, coco = (
        prepare_ground_truth()
    )

    # Generate YOLO26 predictions
    pred26 = predict_model(

        MODEL26,

        images,

        MODEL26_MAPPING,

        "YOLO26s"
    )

    # Generate YOLO11 predictions
    pred11 = predict_model(

        MODEL11,

        images,

        MODEL11_MAPPING,

        "YOLO11s"
    )

    # Ensemble A
    print(
        "\n===== GENERATING ENSEMBLE A ====="
    )

    ensemble_a = fuse_predictions(

        pred26,

        pred11,

        weights=[0.70, 0.30]
    )

    # Ensemble B
    print(
        "\n===== GENERATING ENSEMBLE B ====="
    )

    ensemble_b = fuse_predictions(

        pred26,

        pred11,

        weights=[0.85, 0.15]
    )

    candidates = {

        "YOLO26s_Standalone": pred26,

        "Ensemble_70_30": ensemble_a,

        "Ensemble_85_15": ensemble_b
    }

    # Evaluate all configurations
    records = []

    for name, predictions in candidates.items():

        records.append(

            evaluate_map(

                name,

                predictions,

                metadata,

                coco
            )
        )

    comparison = pd.DataFrame(records)

    comparison = comparison.sort_values(

        "mAP50 (%)",

        ascending=False
    )

    print(
        "\n===== FINAL ENSEMBLE COMPARISON ====="
    )

    print(
        comparison.round(2).to_string(
            index=False
        )
    )

    comparison.to_csv(

        OUTPUT / "ensemble_comparison.csv",

        index=False
    )

    winner = comparison.iloc[0]

    baseline = comparison.loc[

        comparison["Configuration"]
        == "YOLO26s_Standalone"

    ].iloc[0]

    improvement = (

        winner["mAP50 (%)"] -

        baseline["mAP50 (%)"]
    )

    # Require meaningful improvement
    # before selecting two-model inference

    if (

        winner["Configuration"]
        != "YOLO26s_Standalone"

        and improvement >= 2.0
    ):

        selected = winner["Configuration"]

    else:

        selected = "YOLO26s_Standalone"

    print(
        "\n===== SELECTED CONFIGURATION ====="
    )

    print(
        "Highest scoring:",
        winner["Configuration"]
    )

    print(
        "Maximum mAP50 improvement:",
        round(improvement, 2),
        "pp"
    )

    print("Selected:", selected)

    # Optimize deployment thresholds
    optimized = optimize_thresholds(

        candidates[selected],

        metadata,

        coco
    )

    settings = {

        "configuration": selected,

        "image_size": IMAGE_SIZE,

        "inference_confidence": MIN_CONFIDENCE,

        "half": True,

        "rect": False,

        "nms_iou": 0.7,

        "max_det": 300,

        "confidence_thresholds": optimized,

        "class_names": CLASSES,

        "model26_path": str(MODEL26),

        "model11_path": str(MODEL11),

        "model26_mapping": MODEL26_MAPPING,

        "model11_mapping": MODEL11_MAPPING,

        "wbf_iou": 0.55,

        "wbf_weights": {

            "Ensemble_70_30": [0.70, 0.30],

            "Ensemble_85_15": [0.85, 0.15]

        }.get(selected),

        "training_epochs": 0
    }

    with open(

        OUTPUT / "deployment_config.json",

        "w"

    ) as file:

        json.dump(
            settings,
            file,
            indent=4
        )

    print(
        "\n===== FINAL CONFIDENCE CONFIG ====="
    )

    print(
        json.dumps(
            optimized,
            indent=4
        )
    )

    print("\nReports saved:", OUTPUT)

    print("Training epochs executed: 0")

    clear_gpu()

    print(
        "\n===== ENSEMBLE OPTIMIZATION COMPLETED ====="
    )


if __name__ == "__main__":
    main()