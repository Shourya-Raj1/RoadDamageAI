
from pathlib import Path

import cv2
import json
import time
import math

from ai_engine.detector import RoadDamageDetector


class VideoProcessor:

    def __init__(self, detector=None):

        self.detector = (
            detector if detector is not None
            else RoadDamageDetector()
        )

    def process(self, video_path, output_dir, sample_fps=2):

        video_path = Path(video_path)
        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        if sample_fps <= 0:
            raise ValueError("Sample FPS must be positive")

        if not video_path.is_file():
            raise FileNotFoundError(video_path)

        cap = cv2.VideoCapture(str(video_path))
        writer = None

        if not cap.isOpened():
            cap.release()
            raise RuntimeError("Cannot open video")

        output_video = (
            output_dir /
            f"{video_path.stem}_detected.mp4"
        )

        output_json = (
            output_dir /
            f"{video_path.stem}_detections.json"
        )

        records = []
        frame_number = 0
        processed_frames = 0
        total_detections = 0

        start_time = time.perf_counter()

        try:

            fps = cap.get(cv2.CAP_PROP_FPS)

            if not math.isfinite(fps) or fps <= 0:
                raise RuntimeError("Invalid video FPS")

            width = int(
                cap.get(cv2.CAP_PROP_FRAME_WIDTH)
            )

            height = int(
                cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            )

            total_frames = int(
                cap.get(cv2.CAP_PROP_FRAME_COUNT)
            )

            frame_interval = max(
                1, round(fps / sample_fps)
            )

            actual_sample_fps = fps / frame_interval

            writer = cv2.VideoWriter(
                str(output_video),
                cv2.VideoWriter_fourcc(*"mp4v"),
                actual_sample_fps,
                (width, height)
            )

            if not writer.isOpened():
                raise RuntimeError(
                    "Cannot create output video"
                )

            print("\n===== VIDEO INFORMATION =====")
            print("Video:", video_path.name)
            print("Original FPS:", fps)
            print("Resolution:", width, "x", height)
            print("Total frames:", total_frames)
            print("Frame interval:", frame_interval)
            print("Processing FPS:", actual_sample_fps)

            print("\n===== PROCESSING VIDEO =====")

            while True:

                success, frame = cap.read()

                if not success:
                    break

                if frame_number % frame_interval != 0:

                    frame_number += 1
                    continue

                timestamp = frame_number / fps

                detections = self.detector.detect(frame)

                annotated_frame = (
                    self.detector.draw_detections(
                        frame,
                        detections
                    )
                )

                records.append({
                    "frame_number": frame_number,
                    "timestamp_seconds": round(
                        timestamp, 3
                    ),
                    "detections": detections
                })

                total_detections += len(detections)

                cv2.putText(
                    annotated_frame,
                    f"Time: {timestamp:.2f}s",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

                writer.write(annotated_frame)

                processed_frames += 1

                if processed_frames % 10 == 0:

                    print(
                        f"Processed: {processed_frames} "
                        f"sampled frames | "
                        f"Detections: {total_detections}"
                    )

                frame_number += 1

        finally:

            cap.release()

            if writer is not None:
                writer.release()

        if processed_frames == 0:
            raise RuntimeError("No video frames processed")

        elapsed = time.perf_counter() - start_time

        report = {
            "model": "YOLO26s Distilled",
            "source_video": video_path.name,
            "source_fps": fps,
            "sample_fps": actual_sample_fps,
            "frames_read": frame_number,
            "processed_frames": processed_frames,
            "total_frame_detections": total_detections,
            "processing_time_seconds": round(elapsed, 2),
            "timestamp_method": "frame_index_divided_by_fps",
            "unique_damage_count": None,
            "frames": records
        }

        with open(output_json, "w", encoding="utf-8") as file:

            json.dump(report, file, indent=4)

        print("\n===== PROCESSING COMPLETED =====")

        print("Processed frames:", processed_frames)

        print(
            "Total frame detections:",
            total_detections
        )

        print(
            "Processing time:",
            round(elapsed, 2),
            "seconds"
        )

        print("Output video:", output_video)
        print("JSON report:", output_json)

        return report
