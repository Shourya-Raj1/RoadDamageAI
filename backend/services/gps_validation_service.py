
import math

from fastapi import HTTPException


MAX_GPS_ACCURACY = 20.0

KNOWN_DEMO_HASHES = {
    "6c619cc8a06c2db5345f61e0a1c928178a8e2d9360fe33f755f17c072c94dc1f"
}


def validate_real_video(file_hash):

    if file_hash.lower() in KNOWN_DEMO_HASHES:

        raise HTTPException(
            status_code=422,
            detail=(
                "Known downloaded demo video cannot "
                "be processed with real GPS data."
            )
        )


def validate_real_gps_records(records, video_duration):

    accepted = []

    seen = set()

    for point in sorted(
        records,
        key=lambda p: p["timestamp"]
    ):

        timestamp = point["timestamp"]
        latitude = point["latitude"]
        longitude = point["longitude"]
        accuracy = point.get("accuracy")

        if not all(
            math.isfinite(value)
            for value in [timestamp, latitude, longitude]
        ):
            continue

        if not 0 <= timestamp <= video_duration:
            continue

        if not -90 <= latitude <= 90:
            continue

        if not -180 <= longitude <= 180:
            continue

        if accuracy is not None:

            if not math.isfinite(accuracy):
                continue

            if not 0 <= accuracy <= MAX_GPS_ACCURACY:
                continue

        if timestamp in seen:
            continue

        seen.add(timestamp)

        accepted.append(point)

    if not accepted:

        raise HTTPException(
            status_code=422,
            detail="No valid GPS records within video duration."
        )

    return accepted
