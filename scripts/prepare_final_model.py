from pathlib import Path
from ultralytics import YOLO
import json
import yaml
import hashlib

ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "models" / "yolo11s_v3_best.pt"

DESTINATION = ROOT / "models" / "RoadDamageAI_Final.pt"

CONFIG = ROOT / "config" / "data_final.yaml"

CONFIDENCE_CONFIG = (
    ROOT / "config" / "confidence_config.json"
)

REPORT = ROOT / "reports" / "final_model"

REPORT.mkdir(parents=True, exist_ok=True)


def calculate_hash(path):

    sha256 = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            sha256.update(block)

    return sha256.hexdigest()


def main():

    print("===== FINAL MODEL PREPARATION =====")

    assert SOURCE.exists(), "V3 model not found"

    assert CONFIG.exists(), "Final YAML not found"

    assert CONFIDENCE_CONFIG.exists(), (
        "Confidence configuration not found"
    )

    with open(CONFIG) as file:
        data = yaml.safe_load(file)

    class_names = {
        int(key): value
        for key, value in data["names"].items()
    }

    with open(CONFIDENCE_CONFIG) as file:
        thresholds = json.load(file)

    model = YOLO(str(SOURCE))

    print("\nOriginal class names:")
    print(model.names)

    # Update class-name metadata
    model.model.names = class_names

    # Save as a separate deployment model
    model.save(str(DESTINATION))

    # Reload and verify saved model
    final_model = YOLO(str(DESTINATION))

    assert final_model.names == class_names, (
        "Class name verification failed"
    )

    print("\n===== FINAL DAMAGE CLASSES =====")

    for cls, name in final_model.names.items():

        print(
            f"Class {cls}: {name} | "
            f"Confidence: {thresholds[str(cls)]}"
        )

    metadata = {
        "project": "RoadDamageAI",
        "architecture": "YOLO11s",
        "selected_version": "V3",
        "training_epochs": 50,
        "image_size": 640,
        "number_of_classes": 5,
        "class_names": class_names,
        "confidence_thresholds": thresholds,
        "minimum_confidence": min(
            thresholds.values()
        ),
        "validation_metrics": {
            "precision_percent": 64.51,
            "recall_percent": 57.28,
            "mAP50_percent": 61.22,
            "mAP50_95_percent": 33.65
        },
        "optimized_operating_metrics": {
            "precision_percent": 66.667,
            "recall_percent": 53.778,
            "f1_percent": 59.533
        },
        "model_size_mb": round(
            DESTINATION.stat().st_size / 1024**2,
            2
        ),
        "model_sha256": calculate_hash(
            DESTINATION
        ),
        "test_evaluation_status": "Pending"
    }

    with open(
        REPORT / "model_metadata.json",
        "w"
    ) as file:

        json.dump(metadata, file, indent=4)

    print("\nFinal model:", DESTINATION)

    print(
        "Model size:",
        metadata["model_size_mb"],
        "MB"
    )

    print("Class name verification: PASSED")

    print("Metadata saved:", REPORT)

    print("\n===== FINAL MODEL PREPARED =====")


if __name__ == "__main__":
    main()