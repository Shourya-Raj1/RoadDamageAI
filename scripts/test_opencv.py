
from pathlib import Path

import sys
import cv2
import json
import time
import argparse

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from ai_engine.detector import RoadDamageDetector
from ai_engine.video_processor import VideoProcessor


def test_image(image_path, detector):

    image_path = Path(image_path)

    image = cv2.imread(str(image_path))

    if image is None:
        raise RuntimeError("Cannot read image")

    start = time.perf_counter()

    detections = detector.detect(image)

    elapsed = time.perf_counter() - start

    annotated = detector.draw_detections(
        image,
        detections
    )

    image_dir = ROOT / "outputs" / "images"
    json_dir = ROOT / "outputs" / "json"

    image_dir.mkdir(parents=True, exist_ok=True)
    json_dir.mkdir(parents=True, exist_ok=True)

    output_image = (
        image_dir /
        f"{image_path.stem}_detected.jpg"
    )

    output_json = (
        json_dir /
        f"{image_path.stem}_detections.json"
    )

    if not cv2.imwrite(str(output_image), annotated):
        raise RuntimeError("Cannot save output image")

    report = {
        "image": image_path.name,
        "total_detections": len(detections),
        "processing_time_ms": round(elapsed * 1000, 2),
        "detections": detections
    }

    with open(output_json, "w", encoding="utf-8") as file:

        json.dump(report, file, indent=4)

    print("\n===== IMAGE DETECTION RESULTS =====")

    print(json.dumps(report, indent=4))

    print("\nAnnotated image:", output_image)
    print("JSON report:", output_json)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--image",
        type=str
    )

    parser.add_argument(
        "--video",
        type=str
    )

    parser.add_argument(
        "--sample-fps",
        type=float,
        default=2
    )

    args = parser.parse_args()

    if bool(args.image) == bool(args.video):
        parser.error("Provide either --image or --video")

    print("===== ROADDAMAGEAI OPENCV TEST =====")

    print("OpenCV Version:", cv2.__version__)

    detector = RoadDamageDetector()

    if args.image:

        test_image(args.image, detector)

    elif args.video:

        processor = VideoProcessor(detector)

        processor.process(
            video_path=args.video,
            output_dir=ROOT / "outputs" / "videos",
            sample_fps=args.sample_fps
        )

    print("\n===== OPENCV TEST COMPLETED =====")


if __name__ == "__main__":
    main()
