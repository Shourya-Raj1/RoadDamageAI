from pathlib import Path
from sahi import AutoDetectionModel
from sahi.predict import (
    get_prediction,
    get_sliced_prediction
)
from PIL import Image
import matplotlib.pyplot as plt
import random
import torch
import time

ROOT = Path(__file__).resolve().parents[1]

MODEL = ROOT / "models" / "yolo11s_v3_best.pt"

DATASET = ROOT / "datasets" / "RDD_SPLIT" / "val"

OUTPUT = ROOT / "reports" / "sliced_inference"

OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(42)


def main():

    print("===== SLICED INFERENCE EXPERIMENT =====")

    assert MODEL.exists(), "Model not found"
    assert torch.cuda.is_available(), "GPU unavailable"

    detection_model = AutoDetectionModel.from_pretrained(
        model_type="ultralytics",
        model_path=str(MODEL),
        confidence_threshold=0.25,
        device="cuda:0",
        image_size=640
    )

    # Select high-resolution validation images
    images = []

    for path in sorted((DATASET / "images").iterdir()):

        if path.suffix.lower() not in {
            ".jpg", ".jpeg", ".png"
        }:
            continue

        with Image.open(path) as img:

            if max(img.size) >= 1500:
                images.append(path)

    assert images, "No high-resolution images found"

    samples = random.sample(
        images,
        min(10, len(images))
    )

    total_normal = 0
    total_sliced = 0
    normal_times = []
    sliced_times = []

    for index, image_path in enumerate(samples, 1):

        print(f"\nImage {index}/{len(samples)}")
        print(image_path.name)

        # Standard inference
        torch.cuda.synchronize()
        start = time.perf_counter()

        normal = get_prediction(
            str(image_path),
            detection_model
        )

        torch.cuda.synchronize()
        normal_time = time.perf_counter() - start

        # Sliced inference
        torch.cuda.synchronize()
        start = time.perf_counter()

        sliced = get_sliced_prediction(
            str(image_path),
            detection_model,
            slice_height=640,
            slice_width=640,
            overlap_height_ratio=0.2,
            overlap_width_ratio=0.2,
            perform_standard_pred=True,
            postprocess_type="GREEDYNMM",
            postprocess_match_metric="IOS",
            postprocess_match_threshold=0.5,
            verbose=0
        )

        torch.cuda.synchronize()
        sliced_time = time.perf_counter() - start

        normal_count = len(
            normal.object_prediction_list
        )

        sliced_count = len(
            sliced.object_prediction_list
        )

        total_normal += normal_count
        total_sliced += sliced_count

        normal_times.append(normal_time)
        sliced_times.append(sliced_time)

        print("Normal detections:", normal_count)
        print("Sliced detections:", sliced_count)

        print(f"Normal time: {normal_time:.3f}s")
        print(f"Sliced time: {sliced_time:.3f}s")

        # Save visual results
        normal.export_visuals(
            export_dir=str(OUTPUT),
            file_name=f"{index}_normal"
        )

        sliced.export_visuals(
            export_dir=str(OUTPUT),
            file_name=f"{index}_sliced"
        )

    print("\n===== FINAL COMPARISON =====")

    print("Images tested:", len(samples))
    print("Normal detections:", total_normal)
    print("Sliced detections:", total_sliced)

    print(
        "Additional detections:",
        total_sliced - total_normal
    )

    print(
        "Average normal inference:",
        round(sum(normal_times) / len(samples), 3),
        "seconds"
    )

    print(
        "Average sliced inference:",
        round(sum(sliced_times) / len(samples), 3),
        "seconds"
    )

    print("Results saved:", OUTPUT)


if __name__ == "__main__":
    main()