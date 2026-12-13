
from pathlib import Path
from collections import Counter
import json
import math

ROOT = Path(__file__).resolve().parents[1]

OUTPUT = ROOT / "outputs" / "videos"

IOU_THRESHOLD = 0.20
MAX_MISSED_FRAMES = 2


def calculate_iou(box1, box2):

    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])

    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    intersection = (
        max(0, x2 - x1) *
        max(0, y2 - y1)
    )

    area1 = (
        max(0, box1[2] - box1[0]) *
        max(0, box1[3] - box1[1])
    )

    area2 = (
        max(0, box2[2] - box2[0]) *
        max(0, box2[3] - box2[1])
    )

    union = area1 + area2 - intersection

    return intersection / union if union else 0


def matching_score(box1, box2):

    iou = calculate_iou(box1, box2)

    if iou >= IOU_THRESHOLD:
        return iou

    # Conservative fallback for small movements
    cx1 = (box1[0] + box1[2]) / 2
    cy1 = (box1[1] + box1[3]) / 2

    cx2 = (box2[0] + box2[2]) / 2
    cy2 = (box2[1] + box2[3]) / 2

    distance = math.hypot(cx1 - cx2, cy1 - cy2)

    w1 = max(1, box1[2] - box1[0])
    h1 = max(1, box1[3] - box1[1])

    w2 = max(1, box2[2] - box2[0])
    h2 = max(1, box2[3] - box2[1])

    scale = min(
        math.hypot(w1, h1),
        math.hypot(w2, h2)
    )

    area_ratio = min(w1 * h1, w2 * h2) / max(
        w1 * h1, w2 * h2
    )

    if distance <= 0.35 * scale and area_ratio >= 0.5:
        return 0.1 * (1 - distance / scale)

    return 0


def track_damages(report):

    tracks = {}
    next_id = 1
    raw_detections = 0

    for index, frame in enumerate(report["frames"]):

        timestamp = frame["timestamp_seconds"]
        detections = frame["detections"]

        raw_detections += len(detections)

        candidates = []

        # Compare current detections with active tracks
        for det_index, detection in enumerate(detections):

            for track_id, track in tracks.items():

                gap = index - track["last_frame_index"]

                if gap > MAX_MISSED_FRAMES + 1:
                    continue

                if track["class_id"] != detection["class_id"]:
                    continue

                score = matching_score(
                    detection["bbox"],
                    track["last_bbox"]
                )

                if score > 0:
                    candidates.append(
                        (score, det_index, track_id)
                    )

        # Highest scoring matches first
        candidates.sort(reverse=True)

        assignments = {}
        used_tracks = set()

        for score, det_index, track_id in candidates:

            if det_index in assignments:
                continue

            if track_id in used_tracks:
                continue

            assignments[det_index] = track_id
            used_tracks.add(track_id)

        for det_index, detection in enumerate(detections):

            if det_index in assignments:

                track_id = assignments[det_index]

                track = tracks[track_id]

                track["last_bbox"] = detection["bbox"]
                track["last_frame_index"] = index
                track["last_seen_seconds"] = timestamp

                track["occurrences"] += 1

                if detection["confidence"] > track["best_confidence"]:

                    track["best_confidence"] = detection["confidence"]
                    track["best_detection"] = detection.copy()
                    track["best_timestamp_seconds"] = timestamp

                track["max_relative_area"] = max(
                    track["max_relative_area"],
                    detection["relative_area"]
                )

            else:

                track_id = next_id
                next_id += 1

                tracks[track_id] = {

                    "track_id": track_id,

                    "class_id": detection["class_id"],

                    "damage_type": detection["damage_type"],

                    "first_seen_seconds": timestamp,

                    "last_seen_seconds": timestamp,

                    "last_frame_index": index,

                    "last_bbox": detection["bbox"],

                    "occurrences": 1,

                    "best_confidence": detection["confidence"],

                    "best_detection": detection.copy(),

                    "best_timestamp_seconds": timestamp,

                    "max_relative_area": detection["relative_area"]
                }

            detection["track_id"] = track_id

    damage_tracks = list(tracks.values())

    class_summary = Counter(
        track["damage_type"]
        for track in damage_tracks
    )

    repeated = raw_detections - len(damage_tracks)

    reduction = (
        repeated / raw_detections * 100
        if raw_detections else 0
    )

    report["tracking"] = {

        "method": "class_aware_iou_centroid",

        "raw_detections": raw_detections,

        "estimated_unique_tracks": len(damage_tracks),

        "associated_repeat_detections": repeated,

        "reduction_percentage": round(reduction, 2),

        "class_summary": dict(class_summary)
    }

    report["damage_tracks"] = damage_tracks

    return report


def main():

    print("===== ROADDAMAGEAI DAMAGE TRACKING =====")

    reports = sorted(
        OUTPUT.glob("*_detections.json")
    )

    if not reports:

        raise FileNotFoundError(
            "No video detection JSON found"
        )

    for path in reports:

        print("\nInput report:", path.name)

        with open(path, "r", encoding="utf-8") as file:
            report = json.load(file)

        result = track_damages(report)

        output_path = (
            OUTPUT /
            f"{path.stem}_tracked.json"
        )

        with open(output_path, "w", encoding="utf-8") as file:

            json.dump(result, file, indent=4)

        tracking = result["tracking"]

        print("\n===== TRACKING RESULTS =====")

        print(
            "Original detections:",
            tracking["raw_detections"]
        )

        print(
            "Estimated unique tracks:",
            tracking["estimated_unique_tracks"]
        )

        print(
            "Associated repeat detections:",
            tracking["associated_repeat_detections"]
        )

        print(
            "Reduction:",
            tracking["reduction_percentage"],
            "%"
        )

        print("\n===== DAMAGE TYPE SUMMARY =====")

        for damage, count in tracking["class_summary"].items():
            print(f"{damage}: {count}")

        print("\nTracked report:", output_path)

    print("\n===== DAMAGE TRACKING COMPLETED =====")


if __name__ == "__main__":
    main()
