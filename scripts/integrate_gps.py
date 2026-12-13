
from pathlib import Path
import sys
import json
import math
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.services.gps_service import (
    find_nearest_gps
)

SEVERITY_OUTPUT = ROOT / "outputs" / "severity"
VIDEO_OUTPUT = ROOT / "outputs" / "videos"

GPS_OUTPUT = ROOT / "outputs" / "gps"

GPS_OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)

GPS_INTERVAL = 1.0
MAX_TIME_DIFFERENCE = 3.0


# ==========================================
# GET VIDEO DURATION
# ==========================================

def get_video_duration(source_video):

    video_stem = Path(source_video).stem

    report_path = (
        VIDEO_OUTPUT /
        f"{video_stem}_detections.json"
    )

    if not report_path.is_file():
        raise FileNotFoundError(report_path)

    with open(
        report_path,
        "r",
        encoding="utf-8"
    ) as file:

        report = json.load(file)

    fps = report["source_fps"]
    frames = report["frames_read"]

    if fps <= 0:
        raise ValueError("Invalid video FPS")

    return frames / fps


# ==========================================
# GENERATE SIMULATED GPS DATA
# ==========================================

def generate_demo_gps(duration):

    print("\n===== GENERATING DEMO GPS =====")

    # Synthetic coordinates used only for testing.
    # These are not the actual video locations.

    start_latitude = 23.5204
    start_longitude = 87.3119

    latitude_step = 0.00004
    longitude_step = 0.00003

    records = []

    total_records = (
        math.floor(duration / GPS_INTERVAL) + 1
    )

    for index in range(total_records):

        timestamp = index * GPS_INTERVAL

        records.append({

            "timestamp": round(timestamp, 3),

            "latitude": round(
                start_latitude
                + index * latitude_step,
                7
            ),

            "longitude": round(
                start_longitude
                + index * longitude_step,
                7
            ),

            "accuracy": None,

            "gps_source": "simulated"
        })

    print("GPS source: SIMULATED")

    print("GPS interval:", GPS_INTERVAL)

    print("GPS records:", len(records))

    return records


# ==========================================
# SYNCHRONIZE DAMAGE RECORDS
# ==========================================

def synchronize_report(report):

    source_video = report["source_video"]

    duration = get_video_duration(
        source_video
    )

    print("\n===== VIDEO INFORMATION =====")

    print("Video:", source_video)

    print(
        "Duration:",
        round(duration, 2),
        "seconds"
    )

    gps_records = generate_demo_gps(
        duration
    )

    synchronized = []
    failed = []

    time_differences = []

    severity_counts = Counter({
        "Low": 0,
        "Medium": 0,
        "High": 0
    })

    print("\n===== GPS SYNCHRONIZATION =====")

    for damage in report["damage_records"]:

        timestamp = damage["timestamp_seconds"]

        result = find_nearest_gps(

            detection_timestamp=timestamp,

            gps_records=gps_records,

            max_time_difference=(
                MAX_TIME_DIFFERENCE
            )
        )

        if result["status"] == "failed":

            failed.append({

                **damage,

                "gps_status": "failed",

                "gps_reason": result["reason"],

                "latitude": None,

                "longitude": None,

                "gps_source": "simulated"
            })

            print(
                f"Track {damage['track_id']}: "
                "GPS FAILED"
            )

            continue

        record = {

            **damage,

            "gps_status": "success",

            "gps_timestamp": result[
                "gps_timestamp"
            ],

            "latitude": result["latitude"],

            "longitude": result["longitude"],

            "gps_accuracy": result["accuracy"],

            "gps_time_difference": result[
                "time_difference"
            ],

            "gps_source": "simulated",

            "location_verified": False
        }

        synchronized.append(record)

        time_differences.append(
            result["time_difference"]
        )

        severity_counts[
            record["severity_level"]
        ] += 1

        print(

            f"Track {record['track_id']} | "

            f"Time: {timestamp:.2f}s | "

            f"Latitude: {record['latitude']} | "

            f"Longitude: {record['longitude']} | "

            f"Severity: {record['severity_level']} | "

            f"GPS difference: "
            f"{record['gps_time_difference']}s"
        )

    total = len(report["damage_records"])

    success_rate = (

        len(synchronized) / total * 100

        if total else None
    )

    average_difference = (

        sum(time_differences)
        / len(time_differences)

        if time_differences

        else None
    )

    return {

        "source_video": source_video,

        "video_duration_seconds": round(
            duration, 3
        ),

        "gps_source": "simulated",

        "location_verified": False,

        "warning": (
            "GPS coordinates are simulated "
            "and must not be treated as actual "
            "road damage locations."
        ),

        "gps_interval_seconds": GPS_INTERVAL,

        "total_gps_records": len(gps_records),

        "total_accepted_damage_tracks": total,

        "gps_synchronized_tracks": len(
            synchronized
        ),

        "gps_failed_tracks": len(failed),

        "gps_sync_success_rate": (
            round(success_rate, 2)
            if success_rate is not None
            else None
        ),

        "average_time_difference": (
            round(average_difference, 3)
            if average_difference is not None
            else None
        ),

        "max_time_difference": (
            max(time_differences)
            if time_differences
            else None
        ),

        "severity_summary": dict(
            severity_counts
        ),

        "gps_records": gps_records,

        "damage_records": synchronized,

        "failed_records": failed
    }


# ==========================================
# MAIN PROCESS
# ==========================================

def main():

    print(
        "===== ROADDAMAGEAI GPS INTEGRATION ====="
    )

    reports = sorted(
        SEVERITY_OUTPUT.glob("*_severity.json")
    )

    if not reports:

        raise FileNotFoundError(
            "No severity report found"
        )

    for path in reports:

        print("\nInput report:", path.name)

        with open(
            path,
            "r",
            encoding="utf-8"
        ) as file:

            report = json.load(file)

        result = synchronize_report(report)

        output_path = (
            GPS_OUTPUT /
            f"{path.stem}_gps.json"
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

        print(
            "\n===== FINAL GPS SUMMARY ====="
        )

        print(
            "GPS source:",
            result["gps_source"]
        )

        print(
            "GPS records:",
            result["total_gps_records"]
        )

        print(
            "Accepted damage tracks:",
            result["total_accepted_damage_tracks"]
        )

        print(
            "GPS synchronized:",
            result["gps_synchronized_tracks"]
        )

        print(
            "GPS failed:",
            result["gps_failed_tracks"]
        )

        print(
            "Synchronization success (%):",
            result["gps_sync_success_rate"]
        )

        print(
            "Average time difference:",
            result["average_time_difference"],
            "seconds"
        )

        print(
            "Maximum time difference:",
            result["max_time_difference"],
            "seconds"
        )

        print(
            "\nReport saved:",
            output_path
        )

    print(
        "\n===== GPS INTEGRATION COMPLETED ====="
    )


if __name__ == "__main__":
    main()
