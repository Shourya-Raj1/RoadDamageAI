
import math
from pathlib import Path

import cv2
from fastapi import HTTPException


def validate_video_content(file_path):

    path = Path(file_path)

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Video file not found."
        )

    if path.stat().st_size == 0:
        raise HTTPException(
            status_code=422,
            detail="Video file is empty."
        )

    cap = cv2.VideoCapture(str(path))

    try:

        if not cap.isOpened():
            raise HTTPException(
                status_code=422,
                detail=(
                    "Invalid, corrupted or unsupported "
                    "video file."
                )
            )

        fps = cap.get(cv2.CAP_PROP_FPS)

        frame_count = cap.get(
            cv2.CAP_PROP_FRAME_COUNT
        )

        width = cap.get(
            cv2.CAP_PROP_FRAME_WIDTH
        )

        height = cap.get(
            cv2.CAP_PROP_FRAME_HEIGHT
        )

        if not all(
            math.isfinite(value)
            for value in [
                fps,
                frame_count,
                width,
                height
            ]
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid video metadata."
            )

        if (
            fps <= 0
            or frame_count <= 0
            or width <= 0
            or height <= 0
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid video metadata."
            )

        success, frame = cap.read()

        if (
            not success
            or frame is None
            or frame.size == 0
        ):
            raise HTTPException(
                status_code=422,
                detail="Unable to decode video frames."
            )

        return {
            "status": "valid",
            "fps": fps,
            "total_frames": int(frame_count),
            "width": int(width),
            "height": int(height),
            "duration_seconds": round(
                frame_count / fps, 3
            )
        }

    except cv2.error as exc:

        raise HTTPException(
            status_code=422,
            detail="Video decoding failed."
        ) from exc

    finally:

        cap.release()


def validate_image_content(file_path):

    path = Path(file_path)

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Image file not found."
        )

    try:

        image = cv2.imread(str(path))

        if image is None or image.size == 0:

            raise HTTPException(
                status_code=422,
                detail="Invalid or corrupted image file."
            )

        height, width = image.shape[:2]

        return {
            "status": "valid",
            "width": width,
            "height": height
        }

    except cv2.error as exc:

        raise HTTPException(
            status_code=422,
            detail="Image decoding failed."
        ) from exc


def validate_media_content(file_path, file_type):

    if file_type == "video":

        return validate_video_content(file_path)

    if file_type == "image":

        return validate_image_content(file_path)

    raise HTTPException(
        status_code=400,
        detail="Unsupported media type."
    )
