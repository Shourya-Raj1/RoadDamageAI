from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== ROADDAMAGEAI TRIAL TRAINING =====")

    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    model = YOLO("yolo11n.pt")

    results = model.train(
        data=str(ROOT / "config" / "data.yaml"),
        epochs=1,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=0.05,
        optimizer="auto",
        project=str(ROOT / "runs"),
        name="Trial_GPU_Training",
        save=True,
        plots=True,
        cache=False,
        amp=True,
        seed=42
    )

    print("Trial training completed!")


if __name__ == "__main__":
    main()