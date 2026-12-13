from pathlib import Path
from ultralytics import YOLO
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "yolo11s_v3_best.pt"
DATA = ROOT / "config" / "data.yaml"

OUTPUT = ROOT / "reports" / "resolution_analysis_yolo11s"
OUTPUT.mkdir(parents=True, exist_ok=True)


def main():

    assert MODEL.exists(), "Baseline model not found"
    assert torch.cuda.is_available(), "GPU not available"

    results = []

    for size in [640, 800, 960]:

        print(f"\n===== TESTING RESOLUTION {size} =====")

        model = YOLO(str(MODEL))

        metrics = model.val(
            data=str(DATA),
            split="val",
            imgsz=size,
            batch=4,
            device=0,
            workers=2,
            conf=0.001,
            iou=0.7,
            augment=False,
            plots=True,
            project=str(ROOT / "runs"),
            name=f"YOLO11s_Resolution_{size}"
        )

        class4_recall = None
        class4_map50 = None

        for index, cls in enumerate(
            metrics.box.ap_class_index
        ):
            if int(cls) == 4:
                p, r, ap50, ap = metrics.box.class_result(index)

                class4_recall = float(r * 100)
                class4_map50 = float(ap50 * 100)

        results.append({
            "Resolution": size,
            "Precision (%)": metrics.box.mp * 100,
            "Recall (%)": metrics.box.mr * 100,
            "mAP50 (%)": metrics.box.map50 * 100,
            "mAP50-95 (%)": metrics.box.map * 100,
            "Class_4 Recall (%)": class4_recall,
            "Class_4 mAP50 (%)": class4_map50,
            "Inference (ms)": metrics.speed["inference"]
        })

        del model
        torch.cuda.empty_cache()

    df = pd.DataFrame(results)

    print("\n===== RESOLUTION COMPARISON =====")
    print(df.round(2).to_string(index=False))

    df.to_csv(
        OUTPUT / "resolution_comparison.csv",
        index=False
    )

    print("\nReport saved:", OUTPUT)


if __name__ == "__main__":
    main()