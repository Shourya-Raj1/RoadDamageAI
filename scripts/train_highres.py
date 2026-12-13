from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== HIGH RESOLUTION TRAINING V3 =====")

    # Verify GPU
    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    # Load fine-tuned V2 model
    model_path = (
        ROOT / "runs"
        / "RoadDamage_YOLO11n_Optimized_V2"
        / "weights"
        / "best.pt"
    )

    assert model_path.exists(), "V2 model not found"

    print("Loading model:", model_path)

    model = YOLO(str(model_path))

    results = model.train(

        data=str(ROOT / "config" / "data.yaml"),

        # High-resolution configuration
        epochs=30,
        imgsz=960,
        batch=4,
        device=0,
        workers=2,
        fraction=1.0,

        # Optimization
        optimizer="AdamW",
        lr0=0.0005,
        lrf=0.01,
        weight_decay=0.0005,
        cos_lr=True,
        warmup_epochs=3,

        # Training control
        patience=10,
        amp=True,
        cache=False,

        # Output configuration
        project=str(ROOT / "runs"),
        name="RoadDamage_YOLO11n_HighRes_V3",
        save=True,
        save_period=5,
        plots=True,
        seed=42
    )

    print("\n===== HIGH RESOLUTION TRAINING COMPLETED =====")
    print("Results:", results.save_dir)


if __name__ == "__main__":
    main()