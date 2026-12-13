from pathlib import Path
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():

    print("===== YOLO11s GPU TRIAL =====")

    assert torch.cuda.is_available(), "GPU not available"

    print("GPU:", torch.cuda.get_device_name(0))

    memory = torch.cuda.get_device_properties(0).total_memory

    print(f"GPU Memory: {memory / 1024**3:.2f} GB")

    # Load pretrained YOLO11 Small model
    model = YOLO("yolo11s.pt")

    results = model.train(
        data=str(ROOT / "config" / "data.yaml"),

        epochs=1,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        fraction=0.05,

        optimizer="auto",
        amp=True,
        cache=False,

        project=str(ROOT / "runs"),
        name="YOLO11s_GPU_Trial",

        save=True,
        plots=True,
        seed=42
    )

    print("\n===== TRIAL COMPLETED =====")
    print("Results:", results.save_dir)


if __name__ == "__main__":
    main()