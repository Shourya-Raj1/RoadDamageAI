
import argparse
import csv
import json
import hashlib
import math
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timedelta

import cv2


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = BASE_DIR / "outputs" / "real_gps"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Configuration

MAX_GPS_ACCURACY = 20.0

MAX_TIME_DIFFERENCE = 3.0

ALLOWED_PROVIDERS = {"gps", "fused"}


# Known downloaded sample videos

DEMO_VIDEO_HASHES = {
    "6c619cc8a06c2db5345f61e0a1c928178a8e2d9360fe33f755f17c072c94dc1f"
}


def parse_timestamp(value):

    timestamp = datetime.fromisoformat(
        value.strip().replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        raise ValueError("Timestamp must include timezone.")

    return timestamp


def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest()


def get_video_metadata(video_path):

    cap = cv2.VideoCapture(str(video_path))

    try:

        if not cap.isOpened():
            raise ValueError("Unable to open video.")

        fps = cap.get(cv2.CAP_PROP_FPS)

        frames = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        width = int(
            cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        )

        height = int(
            cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        )

        if not math.isfinite(fps) or fps <= 0 or frames <= 0:
            raise ValueError("Invalid video metadata.")

        return {
            "fps": fps,
            "total_frames": frames,
            "width": width,
            "height": height,
            "duration": frames / fps
        }

    finally:

        cap.release()


def read_csv_gps(csv_path):

    records = []

    with open(
        csv_path,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        required = {"time", "lat", "lon"}

        if not required.issubset(
            set(reader.fieldnames or [])
        ):
            raise ValueError("Required CSV columns missing.")

        for row in reader:

            try:

                records.append({
                    "time": parse_timestamp(row["time"]),
                    "latitude": float(row["lat"]),
                    "longitude": float(row["lon"]),
                    "accuracy": (
                        float(row["accuracy"])
                        if row.get("accuracy")
                        else None
                    ),
                    "provider": row.get(
                        "provider", "unknown"
                    ).strip().lower()
                })

            except (ValueError, TypeError, KeyError):
                continue

    return records


def read_gpx_gps(gpx_path):

    records = []

    root = ET.parse(gpx_path).getroot()

    for point in root.findall(".//{*}trkpt"):

        try:

            time_element = point.find("{*}time")

            source_element = point.find("{*}src")

            if time_element is None:
                continue

            records.append({
                "time": parse_timestamp(
                    time_element.text
                ),
                "latitude": float(point.attrib["lat"]),
                "longitude": float(point.attrib["lon"]),
                "accuracy": None,
                "provider": (
                    source_element.text.strip().lower()
                    if source_element is not None
                    and source_element.text
                    else "unknown"
                )
            })

        except (ValueError, TypeError, KeyError):
            continue

    return records


def load_gps_records(gps_path):

    extension = gps_path.suffix.lower()

    if extension == ".csv":

        return read_csv_gps(gps_path)

    elif extension == ".gpx":

        return read_gpx_gps(gps_path)

    else:

        raise ValueError(
            "Only CSV and GPX files are supported."
        )


def validate_coordinates(latitude, longitude):

    return (
        math.isfinite(latitude)
        and math.isfinite(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


def synchronize_gps(records, start_time, duration):

    synchronized = []

    rejected = {
        "outside_video_window": 0,
        "invalid_coordinates": 0,
        "poor_accuracy": 0,
        "unsupported_provider": 0,
        "duplicate_timestamp": 0
    }

    end_time = start_time + timedelta(
        seconds=duration
    )

    seen = set()

    for record in sorted(
        records,
        key=lambda item: item["time"]
    ):

        if not (
            start_time <= record["time"] <= end_time
        ):

            rejected["outside_video_window"] += 1
            continue

        if not validate_coordinates(
            record["latitude"],
            record["longitude"]
        ):

            rejected["invalid_coordinates"] += 1
            continue

        if record["provider"] not in ALLOWED_PROVIDERS:

            rejected["unsupported_provider"] += 1
            continue

        accuracy = record["accuracy"]

        if accuracy is not None and (
            not math.isfinite(accuracy)
            or accuracy < 0
            or accuracy > MAX_GPS_ACCURACY
        ):

            rejected["poor_accuracy"] += 1
            continue

        relative_time = round(
            (
                record["time"] - start_time
            ).total_seconds(),
            3
        )

        if relative_time in seen:

            rejected["duplicate_timestamp"] += 1
            continue

        seen.add(relative_time)

        synchronized.append({
            "timestamp": relative_time,
            "latitude": record["latitude"],
            "longitude": record["longitude"],
            "accuracy": accuracy
        })

    return synchronized, rejected


def analyze_coverage(records, duration):

    if not records:

        return {
            "gps_points": 0,
            "coverage_percentage": 0,
            "maximum_gap_seconds": None
        }

    timestamps = [
        record["timestamp"]
        for record in records
    ]

    gaps = [
        timestamps[0],
        duration - timestamps[-1]
    ]

    for index in range(1, len(timestamps)):

        gaps.append(
            timestamps[index] - timestamps[index - 1]
        )

    # Calculate time covered within nearest-GPS tolerance

    intervals = []

    for timestamp in timestamps:

        intervals.append((
            max(0, timestamp - MAX_TIME_DIFFERENCE),
            min(duration, timestamp + MAX_TIME_DIFFERENCE)
        ))

    merged = []

    for start, end in intervals:

        if merged and start <= merged[-1][1]:

            merged[-1][1] = max(
                merged[-1][1], end
            )

        else:

            merged.append([start, end])

    covered_time = sum(
        end - start
        for start, end in merged
    )

    return {
        "gps_points": len(records),
        "first_gps_seconds": timestamps[0],
        "last_gps_seconds": timestamps[-1],
        "initial_gap_seconds": round(timestamps[0], 3),
        "final_gap_seconds": round(
            duration - timestamps[-1], 3
        ),
        "maximum_gap_seconds": round(max(gaps), 3),
        "coverage_percentage": round(
            covered_time / duration * 100, 2
        )
    }


def main():

    parser = argparse.ArgumentParser(
        description="RoadDamageAI Real GPS Converter"
    )

    parser.add_argument("--video", required=True)

    parser.add_argument("--gps", required=True)

    parser.add_argument("--start", required=True)

    parser.add_argument(
        "--validate-only",
        action="store_true"
    )

    parser.add_argument(
        "--media-id",
        type=int,
        default=None
    )

    parser.add_argument(
        "--sample-fps",
        type=float,
        default=2.0
    )

    args = parser.parse_args()

    if not 0.5 <= args.sample_fps <= 5:
        parser.error("Sample FPS must be between 0.5 and 5.")

    video_path = Path(args.video).resolve()

    gps_path = Path(args.gps).resolve()

    if not video_path.is_file():
        raise FileNotFoundError(video_path)

    if not gps_path.is_file():
        raise FileNotFoundError(gps_path)

    print("\n===== ROADDAMAGEAI GPS CONVERTER =====")

    video_hash = calculate_file_hash(video_path)

    known_demo = video_hash in DEMO_VIDEO_HASHES

    print("\nVideo:", video_path.name)

    print("SHA256:", video_hash)

    print("Known demo video:", known_demo)

    metadata = get_video_metadata(video_path)

    start_time = parse_timestamp(args.start)

    duration = metadata["duration"]

    print("\n===== VIDEO METADATA =====")

    for key, value in metadata.items():

        print(f"{key}: {value}")

    print("Video start:", start_time.isoformat())

    print(
        "Video end:",
        (
            start_time + timedelta(seconds=duration)
        ).isoformat()
    )

    raw_records = load_gps_records(gps_path)

    synchronized, rejected = synchronize_gps(
        raw_records,
        start_time,
        duration
    )

    coverage = analyze_coverage(
        synchronized,
        duration
    )

    print("\n===== GPS VALIDATION =====")

    print("Total GPS records:", len(raw_records))

    print("Accepted GPS records:", len(synchronized))

    print("\nRejected records:")

    for reason, count in rejected.items():

        print(f"{reason}: {count}")

    print("\n===== GPS COVERAGE =====")

    for key, value in coverage.items():

        print(f"{key}: {value}")

    if known_demo:

        print(
            "\nBLOCKED: Known downloaded demo video."
        )

        print(
            "Cannot associate unrelated GPS data "
            "with this video."
        )

        print("No real GPS payload generated.")

        return

    if not synchronized:

        print("\nFAILED: No valid GPS records.")

        return

    if args.validate_only:

        print("\nVALIDATION COMPLETED.")

        print("No API payload generated.")

        return

    if args.media_id is None or args.media_id <= 0:

        parser.error(
            "A valid --media-id is required "
            "to generate an API payload."
        )

    print(
        "\nConfirm that the video and GPS "
        "were recorded simultaneously."
    )

    confirmation = input(
        "Confirm genuine association (yes/no): "
    ).strip().lower()

    if confirmation != "yes":

        print("Payload generation cancelled.")

        return

    payload = {
        "media_id": args.media_id,
        "gps_mode": "real",
        "sample_fps": args.sample_fps,
        "gps_records": synchronized
    }

    output_file = (
        OUTPUT_DIR /
        f"{video_path.stem}_gps_payload.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            payload,
            file,
            indent=4,
            allow_nan=False
        )

    print("\n===== CONVERSION COMPLETED =====")

    print("Output:", output_file)

    print("GPS records:", len(synchronized))

    print(
        "Note: GPS coordinates represent "
        "estimated camera locations."
    )

    if any(
        point["accuracy"] is None
        for point in synchronized
    ):

        print(
            "WARNING: Some GPS points have "
            "unknown accuracy."
        )

    if coverage["coverage_percentage"] < 100:

        print(
            "WARNING: Incomplete GPS coverage. "
            "Some detections may remain ungeotagged."
        )


if __name__ == "__main__":

    main()
