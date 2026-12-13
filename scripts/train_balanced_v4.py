from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI V4 OPTIMIZATION =====")

    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    model_path = ROOT / "models" / "yolo11s_v3_best.pt"

    data_path = ROOT / "config" / "data_balanced.yaml"

    assert model_path.exists(), "V3 model not found"
    assert data_path.exists(), "Balanced YAML not found"

    model = YOLO(str(model_path))

    results = model.train(

        data=str(data_path),

        # Training configuration
        epochs=15,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=1.0,

        # Conservative fine-tuning
        optimizer="AdamW",
        lr0=0.0001,
        lrf=0.1,
        weight_decay=0.0005,
        cos_lr=True,
        warmup_epochs=1,

        # Augmentation
        mosaic=0.5,
        close_mosaic=5,

        # Training control
        patience=5,
        amp=True,
        cache=False,

        # Output configuration
        project=str(ROOT / "runs"),
        name="RoadDamage_YOLO11s_Balanced_V4",

        save=True,
        save_period=1,
        plots=True,
        seed=42
    )

    print("\n===== V4 OPTIMIZATION COMPLETED =====")
    print("Results:", results.save_dir)


if __name__ == "__main__":
    main()