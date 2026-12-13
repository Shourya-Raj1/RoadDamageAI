from pathlib import Path
from ultralytics import YOLO
from collections import Counter
import pandas as pd
import torch
import yaml
import os
import shutil
import gc
import re

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "datasets" / "RDD_SPLIT"

OUTPUT = ROOT / "reports" / "yolo26_model_comparison"

EVAL_DATA = ROOT / "datasets" / "INDIA_YOLO26_COMPARISON"

OUTPUT.mkdir(parents=True, exist_ok=True)

IMAGE_SIZE = 640
BATCH_SIZE = 4

MODELS = {
    "RoadDamageAI_V3": (
        ROOT / "models" / "RoadDamageAI_Final.pt"
    ),

    "YOLO26s_Distilled": (
        ROOT / "models" / "external" /
        "yolo26s_distilled.pt"
    )
}

TARGET_CLASSES = {
    0: "Longitudinal Crack",
    1: "Transverse Crack",
    2: "Alligator Crack",
    4: "Pothole"
}


# ==========================================
# CORRECTED CLASS NAME NORMALIZATION
# ==========================================

def normalize_name(name):

    name = str(name).lower().strip()

    # Remove codes inside parentheses
    # Example: Longitudinal Crack (D00)
    name = re.sub(r"\([^)]*\)", "", name)

    # Remove spaces and special characters
    name = re.sub(r"[^a-z0-9]", "", name)

    return name


CLASS_ALIASES = {
    0: {
        "longitudinalcrack",
        "longitudinalcracking",
        "longitudinal",
        "d00"
    },

    1: {
        "transversecrack",
        "transversecracking",
        "transverse",
        "d10"
    },

    2: {
        "alligatorcrack",
        "alligatorcracking",
        "alligator",
        "crocodilecrack",
        "d20"
    },

    4: {
        "pothole",
        "potholes",
        "d40"
    }
}


# ==========================================
# VERIFY MODEL CLASS MAPPING
# ==========================================

def identify_mapping(model):

    print("\n===== MODEL CLASS VERIFICATION =====")

    mapping = {}

    for class_id, name in model.names.items():

        normalized = normalize_name(name)

        print(
            f"Class {class_id}: {name} "
            f"-> {normalized}"
        )

        for original_id, aliases in CLASS_ALIASES.items():

            if normalized in aliases:

                if original_id in mapping:

                    raise RuntimeError(
                        f"Duplicate semantic class: {name}"
                    )

                mapping[original_id] = int(class_id)

    missing = set(TARGET_CLASSES) - set(mapping)

    if missing:

        missing_names = [
            TARGET_CLASSES[cls]
            for cls in sorted(missing)
        ]

        raise RuntimeError(
            f"Unable to verify classes: {missing_names}"
        )

    print("\nVerified class mapping:")

    for original_id, model_id in mapping.items():

        print(
            f"{TARGET_CLASSES[original_id]}: "
            f"Dataset ID {original_id} "
            f"-> Model ID {model_id}"
        )

    return mapping


# ==========================================
# PREPARE COMMON FOUR-CLASS DATASET
# ==========================================

def prepare_dataset(model_name, model, mapping, images):

    destination = EVAL_DATA / model_name

    image_dir = destination / "images"
    label_dir = destination / "labels"

    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)

    counts = Counter()
    image_list = []

    for source_image in images:

        target_image = image_dir / source_image.name

        # Hard links avoid unnecessary storage usage
        if not target_image.exists():

            try:

                os.link(source_image, target_image)

            except OSError:

                shutil.copy2(
                    source_image,
                    target_image
                )

        source_label = (
            DATASET / "val" / "labels" /
            f"{source_image.stem}.txt"
        )

        target_label = (
            label_dir / f"{source_image.stem}.txt"
        )

        if not source_label.exists():

            raise FileNotFoundError(
                f"Missing label: {source_label}"
            )

        new_labels = []

        for line in source_label.read_text(
            encoding="utf-8"
        ).splitlines():

            parts = line.split()

            if len(parts) != 5:
                continue

            old_class = int(float(parts[0]))

            # Exclude Other Road Damage
            if old_class not in mapping:
                continue

            # Convert dataset ID to model class ID
            parts[0] = str(mapping[old_class])

            new_labels.append(" ".join(parts))

        # Remove duplicate annotations
        new_labels = list(dict.fromkeys(new_labels))

        for line in new_labels:

            counts[int(line.split()[0])] += 1

        target_label.write_text(
            "\n".join(new_labels),
            encoding="utf-8"
        )

        image_list.append(
            target_image.resolve().as_posix()
        )

    list_path = destination / "validation_images.txt"

    list_path.write_text(
        "\n".join(image_list),
        encoding="utf-8"
    )

    config = {
        "path": destination.resolve().as_posix(),

        "train": list_path.resolve().as_posix(),

        "val": list_path.resolve().as_posix(),

        "nc": len(model.names),

        "names": {
            int(cls): str(name)
            for cls, name in model.names.items()
        }
    }

    yaml_path = destination / "data.yaml"

    with open(yaml_path, "w") as file:

        yaml.safe_dump(
            config,
            file,
            sort_keys=False
        )

    # Remove outdated dataset cache
    cache_path = destination / "labels.cache"

    if cache_path.exists():

        cache_path.unlink()

    print("\n===== DATASET SUMMARY =====")

    print("Model:", model_name)

    print("Images:", len(images))

    print("Damage instances:", sum(counts.values()))

    for original_id, model_id in mapping.items():

        print(
            f"{TARGET_CLASSES[original_id]}: "
            f"{counts[model_id]}"
        )

    return yaml_path, counts


# ==========================================
# MODEL EVALUATION
# ==========================================

def evaluate_model(model_name, model_path, images):

    print(f"\n===== EVALUATING {model_name} =====")

    if not model_path.exists():

        raise FileNotFoundError(
            f"Model not found: {model_path}"
        )

    print("Checkpoint:", model_path)

    print(
        "Model size:",
        round(model_path.stat().st_size / 1024**2, 2),
        "MB"
    )

    model = YOLO(str(model_path))

    if model.task != "detect":

        raise RuntimeError(
            f"Unsupported model task: {model.task}"
        )

    model.info()

    mapping = identify_mapping(model)

    yaml_path, counts = prepare_dataset(
        model_name,
        model,
        mapping,
        images
    )

    target_classes = sorted(mapping.values())

    reverse_mapping = {
        model_id: original_id
        for original_id, model_id in mapping.items()
    }

    results = model.val(

        data=str(yaml_path),

        split="val",

        imgsz=IMAGE_SIZE,

        batch=BATCH_SIZE,

        device=0,

        workers=2,

        conf=0.001,

        iou=0.7,

        classes=target_classes,

        max_det=300,

        augment=False,

        plots=True,

        save_json=False,

        project=str(ROOT / "runs"),

        name=f"Comparison_{model_name}",

        exist_ok=False
    )

    box = results.box

    rows = []

    for index, cls in enumerate(box.ap_class_index):

        cls = int(cls)

        if cls not in reverse_mapping:
            continue

        original_id = reverse_mapping[cls]

        precision = float(box.p[index])

        recall = float(box.r[index])

        f1 = (
            2 * precision * recall /
            (precision + recall)
            if precision + recall else 0
        )

        rows.append({

            "Model": model_name,

            "Damage": TARGET_CLASSES[original_id],

            "Instances": counts[cls],

            "Precision (%)": precision * 100,

            "Recall (%)": recall * 100,

            "F1 (%)": f1 * 100,

            "AP50 (%)": float(
                box.ap50[index] * 100
            ),

            "AP50-95 (%)": float(
                box.ap[index] * 100
            )
        })

    df = pd.DataFrame(rows)

    if len(df) != 4:

        raise RuntimeError(
            "Not all four classes were evaluated"
        )

    print("\n===== CLASS-WISE RESULTS =====")

    print(
        df.round(2).to_string(index=False)
    )

    df.to_csv(
        OUTPUT / f"{model_name}_classwise.csv",
        index=False
    )

    pothole = df.loc[
        df["Damage"] == "Pothole"
    ].iloc[0]

    summary = {

        "Model": model_name,

        "Precision (%)": df["Precision (%)"].mean(),

        "Recall (%)": df["Recall (%)"].mean(),

        "F1 (%)": df["F1 (%)"].mean(),

        "mAP50 (%)": df["AP50 (%)"].mean(),

        "mAP50-95 (%)": df["AP50-95 (%)"].mean(),

        "Pothole Recall (%)": pothole["Recall (%)"],

        "Pothole AP50 (%)": pothole["AP50 (%)"],

        "Inference (ms)": float(
            results.speed["inference"]
        )
    }

    print("\nResults directory:", results.save_dir)

    del model
    del results

    gc.collect()

    torch.cuda.empty_cache()

    return summary


# ==========================================
# MAIN PROCESS
# ==========================================

def main():

    print("===== YOLO11 vs YOLO26 COMPARISON =====")

    if not torch.cuda.is_available():

        raise RuntimeError("CUDA GPU unavailable")

    print("GPU:", torch.cuda.get_device_name(0))

    print("Image size:", IMAGE_SIZE)

    print("Batch size:", BATCH_SIZE)

    print("Training required: NO")

    images = sorted([

        path for path in
        (DATASET / "val" / "images").iterdir()

        if path.name.lower().startswith("india_")

        and path.suffix.lower() in {
            ".jpg", ".jpeg", ".png"
        }
    ])

    if not images:

        raise RuntimeError(
            "No India validation images found"
        )

    print(
        "\nCommon evaluation images:",
        len(images)
    )

    summaries = []

    for model_name, model_path in MODELS.items():

        summary = evaluate_model(
            model_name,
            model_path,
            images
        )

        summaries.append(summary)

    comparison = pd.DataFrame(summaries)

    comparison = comparison.sort_values(
        "mAP50 (%)",
        ascending=False
    )

    print("\n===== FINAL MODEL COMPARISON =====")

    print(
        comparison.round(2).to_string(index=False)
    )

    comparison.to_csv(
        OUTPUT / "model_comparison.csv",
        index=False
    )

    baseline = comparison.loc[
        comparison["Model"] == "RoadDamageAI_V3"
    ].iloc[0]

    candidate = comparison.loc[
        comparison["Model"] == "YOLO26s_Distilled"
    ].iloc[0]

    print("\n===== YOLO26 IMPROVEMENT ANALYSIS =====")

    metrics = [
        "Precision (%)",
        "Recall (%)",
        "F1 (%)",
        "mAP50 (%)",
        "mAP50-95 (%)",
        "Pothole Recall (%)",
        "Pothole AP50 (%)"
    ]

    improvement_rows = []

    for metric in metrics:

        difference = (
            candidate[metric] - baseline[metric]
        )

        print(
            f"{metric}: {difference:+.2f} pp"
        )

        improvement_rows.append({

            "Metric": metric,

            "YOLO11s V3": baseline[metric],

            "YOLO26s": candidate[metric],

            "Difference (pp)": difference
        })

    pd.DataFrame(improvement_rows).to_csv(

        OUTPUT / "improvement_analysis.csv",

        index=False
    )

    winner = comparison.iloc[0]

    print("\n===== HIGHEST SCORING CANDIDATE =====")

    print("Model:", winner["Model"])

    print(
        "mAP50:",
        round(winner["mAP50 (%)"], 2),
        "%"
    )

    print(
        "Pothole Recall:",
        round(winner["Pothole Recall (%)"], 2),
        "%"
    )

    print("\nReports saved:", OUTPUT)

    print("Training epochs executed: 0")

    print("\n===== COMPARISON COMPLETED =====")


if __name__ == "__main__":
    main()