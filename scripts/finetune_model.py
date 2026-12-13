from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI MODEL OPTIMIZATION =====")

    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    baseline = ROOT / "models" / "baseline_yolo11n_50epochs.pt"

    assert baseline.exists(), "Baseline model not found"

    # Load our previously trained model
    model = YOLO(str(baseline))

    # Fine-tune on the complete training dataset
    results = model.train(
        data=str(ROOT / "config" / "data.yaml"),

        epochs=50,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=1.0,

        # Fine-tuning configuration
        optimizer="AdamW",
        lr0=0.001,
        lrf=0.01,
        weight_decay=0.0005,
        cos_lr=True,
        warmup_epochs=3,

        # Training control
        patience=15,
        amp=True,
        cache=False,

        # Output configuration
        project=str(ROOT / "runs"),
        name="RoadDamage_YOLO11n_Optimized_V2",
        save=True,
        save_period=5,
        plots=True,
        seed=42
    )

    print("===== OPTIMIZATION COMPLETED =====")
    print("Results:", results.save_dir)


if __name__ == "__main__":
    main()