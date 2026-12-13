from pathlib import Path
from ultralytics import YOLO
import pandas as pd
import torch
import gc

ROOT = Path(__file__).resolve().parents[1]

MODEL = (
    ROOT / "models" / "external" /
    "yolo26s_distilled.pt"
)

DATA = (
    ROOT / "datasets" /
    "INDIA_YOLO26_COMPARISON" /
    "YOLO26s_Distilled" / "data.yaml"
)

OUTPUT = ROOT / "reports" / "yolo26_optimization"
OUTPUT.mkdir(parents=True, exist_ok=True)

RESOLUTIONS = [640, 800, 960, 1280]


def main():

    print("===== YOLO26s RESOLUTION OPTIMIZATION =====")

    assert torch.cuda.is_available(), "GPU unavailable"
    assert MODEL.exists(), "Model not found"
    assert DATA.exists(), "Dataset configuration not found"

    print("GPU:", torch.cuda.get_device_name(0))
    print("Training required: NO")

    records = []

    for size in RESOLUTIONS:

        print(f"\n===== TESTING RESOLUTION {size} =====")

        batch = 4 if size <= 960 else 2

        model = None
        results = None

        try:

            model = YOLO(str(MODEL))

            results = model.val(
                data=str(DATA),
                split="val",
                imgsz=size,
                batch=batch,
                device=0,
                workers=2,
                conf=0.001,
                iou=0.7,
                max_det=300,
                augment=False,
                plots=False,
                save_json=False,
                project=str(ROOT / "runs"),
                name=f"YOLO26_Resolution_{size}"
            )

            box = results.box

            class_indices = list(
                map(int, box.ap_class_index)
            )

            pothole_index = class_indices.index(3)

            record = {
                "Resolution": size,
                "Batch": batch,
                "Precision (%)": float(box.mp * 100),
                "Recall (%)": float(box.mr * 100),
                "mAP50 (%)": float(box.map50 * 100),
                "mAP50-95 (%)": float(box.map * 100),
                "Pothole AP50 (%)": float(
                    box.ap50[pothole_index] * 100
                ),
                "Pothole Recall (%)": float(
                    box.r[pothole_index] * 100
                ),
                "Inference (ms)": float(
                    results.speed["inference"]
                )
            }

            records.append(record)

            print("\n===== RESOLUTION RESULT =====")

            for key, value in record.items():
                print(f"{key}: {value:.2f}")

            pd.DataFrame(records).to_csv(
                OUTPUT / "resolution_comparison.csv",
                index=False
            )

        except torch.cuda.OutOfMemoryError:

            print(
                f"Insufficient GPU memory at {size}. "
                "Skipping resolution."
            )

        finally:

            del model
            del results

            gc.collect()
            torch.cuda.empty_cache()

    if not records:
        raise RuntimeError("All evaluations failed")

    comparison = pd.DataFrame(records)

    comparison = comparison.sort_values(
        "mAP50 (%)",
        ascending=False
    )

    print("\n===== FINAL RESOLUTION COMPARISON =====")

    print(
        comparison.round(2).to_string(index=False)
    )

    comparison.to_csv(
        OUTPUT / "resolution_comparison.csv",
        index=False
    )

    best = comparison.iloc[0]

    print("\n===== BEST CONFIGURATION =====")

    print("Resolution:", int(best["Resolution"]))

    print(
        "mAP50:",
        round(best["mAP50 (%)"], 2),
        "%"
    )

    print(
        "Pothole AP50:",
        round(best["Pothole AP50 (%)"], 2),
        "%"
    )

    print("\nTraining epochs executed: 0")

    print("\nReports saved:", OUTPUT)

    print("\n===== OPTIMIZATION COMPLETED =====")


if __name__ == "__main__":
    main()