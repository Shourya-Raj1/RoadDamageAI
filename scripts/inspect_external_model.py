from pathlib import Path
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "external" / "india_kent_yolo11s.pt"

EXPECTED_SIZE = 19179290


def main():

    print("===== EXTERNAL MODEL INSPECTION =====")

    assert MODEL.exists(), "Model file not found"

    assert MODEL.stat().st_size == EXPECTED_SIZE, (
        "Downloaded file size mismatch"
    )

    print("Model:", MODEL)

    print(
        "Model size:",
        round(MODEL.stat().st_size / 1024**2, 2),
        "MB"
    )

    model = YOLO(str(MODEL))

    print("\n===== MODEL INFORMATION =====")

    print("Task:", model.task)

    model.info()

    print("\n===== DAMAGE CLASSES =====")

    print("Total classes:", len(model.names))

    for class_id, name in model.names.items():

        print(f"Class {class_id}: {name}")

    print("\n===== MODEL TRAINING INFORMATION =====")

    args = model.ckpt.get("train_args") or {}

    for key in [
        "model",
        "data",
        "epochs",
        "imgsz",
        "batch",
        "optimizer",
        "lr0"
    ]:

        print(f"{key}: {args.get(key, 'Unavailable')}")

    print("\n===== INSPECTION COMPLETED =====")


if __name__ == "__main__":
    main()