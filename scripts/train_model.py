from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI FULL MODEL TRAINING =====")

    # Verify GPU availability
    assert torch.cuda.is_available(), "CUDA GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    gpu_memory = torch.cuda.get_device_properties(0).total_memory
    print(f"GPU Memory: {gpu_memory / 1024**3:.2f} GB")

    # Verify dataset configuration
    yaml_path = ROOT / "config" / "data.yaml"

    assert yaml_path.exists(), "data.yaml not found"

    # Load pretrained YOLO11n model
    model = YOLO("yolo11n.pt")

    # Full model training
    results = model.train(
        data=str(yaml_path),
        epochs=50,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=1.0,
        optimizer="auto",
        patience=0,
        project=str(ROOT / "runs"),
        name="RoadDamage_YOLO11n_Full",
        save=True,
        save_period=5,
        plots=True,
        cache=False,
        amp=True,
        seed=42
    )

    print("\n===== TRAINING COMPLETED =====")
    print("Results saved at:", results.save_dir)


if __name__ == "__main__":
    main()