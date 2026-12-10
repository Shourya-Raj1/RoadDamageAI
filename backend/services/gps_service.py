
import math


MAX_TIME_DIFFERENCE = 3.0


def find_nearest_gps(
    detection_timestamp,
    gps_records,
    max_time_difference=MAX_TIME_DIFFERENCE
):

    if not math.isfinite(detection_timestamp) or detection_timestamp < 0:
        raise ValueError("Invalid detection timestamp")

    if not gps_records:

        return {
            "status": "failed",
            "reason": "No GPS records available"
        }

    nearest_record = min(
        gps_records,
        key=lambda record: abs(
            record["timestamp"] - detection_timestamp
        )
    )

    time_difference = abs(
        nearest_record["timestamp"]
        - detection_timestamp
    )

    if time_difference > max_time_difference:

        return {
            "status": "failed",
            "reason": "No GPS record within allowed time difference",
            "time_difference": round(time_difference, 3)
        }

    return {
        "status": "success",
        "detection_timestamp": detection_timestamp,
        "gps_timestamp": nearest_record["timestamp"],
        "latitude": nearest_record["latitude"],
        "longitude": nearest_record["longitude"],
        "accuracy": nearest_record.get("accuracy"),
        "time_difference": round(time_difference, 3)
    }
