from pathlib import Path
from ultralytics import YOLO
import torch

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI MODEL EVALUATION =====")

    model_path = (
        ROOT / "runs"
        / "RoadDamage_YOLO11n_Full"
        / "weights"
        / "best.pt"
    )

    assert model_path.exists(), "Model not found"

    model = YOLO(str(model_path))

    device = 0 if torch.cuda.is_available() else "cpu"

    metrics = model.val(
        data=str(ROOT / "config" / "data.yaml"),
        split="test",
        imgsz=640,
        batch=8,
        device=device,
        workers=2,
        plots=True,
        project=str(ROOT / "runs"),
        name="Final_Test_Evaluation"
    )

    print("\n===== FINAL TEST RESULTS =====")

    print(f"Precision: {metrics.box.mp:.4f}")
    print(f"Recall: {metrics.box.mr:.4f}")
    print(f"mAP50: {metrics.box.map50:.4f}")
    print(f"mAP50-95: {metrics.box.map:.4f}")

    print("\nEvaluation completed successfully!")


if __name__ == "__main__":
    main()