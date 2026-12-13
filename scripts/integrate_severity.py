
from pathlib import Path
from collections import Counter

import sys
import json
import cv2

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.services.severity_service import (
    calculate_severity
)

VIDEO_OUTPUT = ROOT / "outputs" / "videos"

SAMPLES = ROOT / "samples"

SEVERITY_OUTPUT = ROOT / "outputs" / "severity"

SEVERITY_OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)


# ==========================================
# GET ORIGINAL VIDEO DIMENSIONS
# ==========================================

def get_video_dimensions(video_path):

    if not video_path.is_file():
        raise FileNotFoundError(video_path)

    cap = cv2.VideoCapture(str(video_path))

    try:

        if not cap.isOpened():
            raise RuntimeError(
                f"Cannot open video: {video_path}"
            )

        width = int(
            cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        )

        height = int(
            cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        )

        if width <= 0 or height <= 0:
            raise ValueError(
                "Invalid video dimensions"
            )

        return width, height

    finally:

        cap.release()


# ==========================================
# FIND REPRESENTATIVE FRAME
# ==========================================

def find_representative_frame(report, track):

    timestamp = track["best_timestamp_seconds"]

    track_id = track["track_id"]

    matching_frames = [
        frame
        for frame in report["frames"]
        if any(
            detection.get("track_id") == track_id
            for detection in frame["detections"]
        )
    ]

    if not matching_frames:
        raise ValueError(
            f"No frames found for track {track_id}"
        )

    return min(
        matching_frames,
        key=lambda frame: abs(
            frame["timestamp_seconds"] - timestamp
        )
    )


# ==========================================
# INTEGRATE EXISTING SEVERITY SERVICE
# ==========================================

def process_report(report):

    video_path = (
        SAMPLES / report["source_video"]
    )

    width, height = get_video_dimensions(
        video_path
    )

    print("\n===== SOURCE VIDEO =====")

    print("Video:", video_path.name)

    print("Width:", width)

    print("Height:", height)

    severity_records = []

    rejected_records = []

    severity_counts = Counter({
        "Low": 0,
        "Medium": 0,
        "High": 0
    })

    tracks = report["damage_tracks"]

    print("\nTotal tracks:", len(tracks))

    print("\n===== CALCULATING SEVERITY =====")

    for track in tracks:

        track_id = track["track_id"]

        detection = track["best_detection"]

        frame = find_representative_frame(
            report,
            track
        )

        # Frame-level damage count proxy.
        # Do not use total video track count.

        total_damages = len(
            frame["detections"]
        )

        result = calculate_severity(

            damage_type=track["damage_type"],

            confidence=track["best_confidence"],

            bounding_box=detection["bbox"],

            image_width=width,

            image_height=height,

            total_damages=total_damages
        )

        if result["status"] == "rejected":

            rejected_records.append({

                "track_id": track_id,

                "damage_type": track["damage_type"],

                "confidence": track["best_confidence"],

                "timestamp_seconds": (
                    track["best_timestamp_seconds"]
                ),

                "reason": result["reason"]
            })

            print(
                f"Track {track_id}: "
                f"REJECTED - {result['reason']}"
            )

            continue

        record = {

            "track_id": track_id,

            "damage_type": track["damage_type"],

            "timestamp_seconds": (
                track["best_timestamp_seconds"]
            ),

            "first_seen_seconds": (
                track["first_seen_seconds"]
            ),

            "last_seen_seconds": (
                track["last_seen_seconds"]
            ),

            "occurrences": track["occurrences"],

            "bounding_box": detection["bbox"],

            "image_width": width,

            "image_height": height,

            "frame_damage_count": total_damages,

            **result
        }

        severity_records.append(record)

        level = result["severity_level"]

        severity_counts[level] += 1

        print(
            f"Track {track_id} | "
            f"{track['damage_type']} | "
            f"Confidence: "
            f"{track['best_confidence']:.2f} | "
            f"Severity: {level} | "
            f"Score: "
            f"{result['severity_score']:.4f}"
        )

    average_severity = (

        sum(
            item["severity_score"]
            for item in severity_records
        ) / len(severity_records)

        if severity_records

        else None
    )

    summary = {

        "source_video": report["source_video"],

        "total_raw_detections": (
            report["tracking"]["raw_detections"]
        ),

        "estimated_unique_tracks": len(tracks),

        "accepted_tracks": len(severity_records),

        "rejected_tracks": len(rejected_records),

        "severity_summary": dict(
            severity_counts
        ),

        "average_severity_score": (
            round(average_severity, 4)

            if average_severity is not None

            else None
        ),

        "severity_method": (
            "existing_area_density_type_heuristic"
        ),

        "density_method": (
            "representative_frame_detection_count"
        ),

        "damage_records": severity_records,

        "rejected_records": rejected_records
    }

    return summary


# ==========================================
# MAIN PROCESS
# ==========================================

def main():

    print(
        "===== ROADDAMAGEAI SEVERITY INTEGRATION ====="
    )

    reports = sorted(
        VIDEO_OUTPUT.glob("*_tracked.json")
    )

    if not reports:

        raise FileNotFoundError(
            "No tracked detection report found"
        )

    for path in reports:

        print("\nInput report:", path.name)

        with open(
            path,
            "r",
            encoding="utf-8"
        ) as file:

            report = json.load(file)

        result = process_report(report)

        output_path = (
            SEVERITY_OUTPUT /
            f"{path.stem}_severity.json"
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                result,
                file,
                indent=4
            )

        print("\n===== FINAL SEVERITY SUMMARY =====")

        print(
            "Raw detections:",
            result["total_raw_detections"]
        )

        print(
            "Estimated unique tracks:",
            result["estimated_unique_tracks"]
        )

        print(
            "Accepted tracks:",
            result["accepted_tracks"]
        )

        print(
            "Rejected tracks:",
            result["rejected_tracks"]
        )

        print(
            "Low severity:",
            result["severity_summary"]["Low"]
        )

        print(
            "Medium severity:",
            result["severity_summary"]["Medium"]
        )

        print(
            "High severity:",
            result["severity_summary"]["High"]
        )

        print(
            "Average severity:",
            result["average_severity_score"]
        )

        print("\nReport saved:", output_path)

    print(
        "\n===== SEVERITY INTEGRATION COMPLETED ====="
    )


if __name__ == "__main__":
    main()
