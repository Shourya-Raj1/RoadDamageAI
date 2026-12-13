from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI YOLO11s FULL TRAINING =====")

    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    yaml_path = ROOT / "config" / "data.yaml"

    assert yaml_path.exists(), "data.yaml not found"

    # Start from original pretrained YOLO11s weights
    model = YOLO(str(ROOT / "yolo11s.pt"))

    results = model.train(

        data=str(yaml_path),

        # Training configuration
        epochs=50,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=1.0,

        # Optimization
        optimizer="auto",
        patience=0,
        amp=True,
        cache=False,

        # Save training results
        project=str(ROOT / "runs"),
        name="RoadDamage_YOLO11s_V3",
        save=True,
        save_period=5,
        plots=True,
        seed=42
    )

    print("\n===== YOLO11s TRAINING COMPLETED =====")
    print("Results:", results.save_dir)


if __name__ == "__main__":
    main()