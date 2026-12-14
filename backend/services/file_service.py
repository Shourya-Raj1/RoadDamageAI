
from pathlib import Path
from uuid import uuid4

import hashlib

from fastapi import UploadFile, HTTPException
from starlette.concurrency import run_in_threadpool

from backend.services.media_validation_service import (
    validate_media_content
)


# ==================================================
# DIRECTORY CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"

IMAGE_DIR = UPLOAD_DIR / "images"

VIDEO_DIR = UPLOAD_DIR / "videos"

IMAGE_DIR.mkdir(parents=True, exist_ok=True)

VIDEO_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# SUPPORTED FILE FORMATS
# ==================================================

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png"
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".avi",
    ".mov",
    ".mkv",
    ".webm",
    ".m4v"
}


# ==================================================
# FILE SIZE LIMITS
# ==================================================

MAX_IMAGE_SIZE = 20 * 1024 * 1024

MAX_VIDEO_SIZE = 200 * 1024 * 1024


# ==================================================
# SHA-256 FILE HASH
# ==================================================

def calculate_file_hash(path):

    digest = hashlib.sha256()

    with open(path, "rb") as stream:

        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b""
        ):

            digest.update(chunk)

    return digest.hexdigest()


# ==================================================
# REGISTERED FILE PATH VALIDATION
# ==================================================

def resolve_registered_file(value):

    path = (BASE_DIR / value).resolve()

    allowed = [
        (BASE_DIR / name).resolve()
        for name in ("uploads", "samples")
    ]

    if not any(
        path.is_relative_to(folder)
        for folder in allowed
    ):

        raise HTTPException(
            status_code=400,
            detail="File must be inside uploads or samples"
        )

    if not path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Media file not found"
        )

    return path


# ==================================================
# SECURE MEDIA UPLOAD
# ==================================================

async def save_uploaded_file(file: UploadFile):

    file_path = None

    try:

        original_name = Path(
            file.filename or ""
        ).name

        extension = Path(
            original_name
        ).suffix.lower()

        # ==========================================
        # STEP 1: FILE EXTENSION VALIDATION
        # ==========================================

        if extension in IMAGE_EXTENSIONS:

            file_type = "image"

            destination = IMAGE_DIR

            max_size = MAX_IMAGE_SIZE

        elif extension in VIDEO_EXTENSIONS:

            file_type = "video"

            destination = VIDEO_DIR

            max_size = MAX_VIDEO_SIZE

        else:

            raise HTTPException(
                status_code=400,
                detail="Unsupported file format"
            )

        # ==========================================
        # STEP 2: GENERATE UNIQUE FILE NAME
        # ==========================================

        unique_name = (
            f"{uuid4().hex}{extension}"
        )

        file_path = destination / unique_name

        total_size = 0

        digest = hashlib.sha256()

        # ==========================================
        # STEP 3: SAVE FILE AND CALCULATE HASH
        # ==========================================

        with open(file_path, "wb") as buffer:

            while chunk := await file.read(
                1024 * 1024
            ):

                total_size += len(chunk)

                if total_size > max_size:

                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "File size exceeds "
                            "allowed limit"
                        )
                    )

                buffer.write(chunk)

                digest.update(chunk)

        # ==========================================
        # STEP 4: EMPTY FILE VALIDATION
        # ==========================================

        if total_size == 0:

            raise HTTPException(
                status_code=400,
                detail="Empty file"
            )

        # ==========================================
        # STEP 5: ACTUAL MEDIA CONTENT VALIDATION
        # ==========================================

        print(
            "[INFO] Validating uploaded media:",
            original_name
        )

        metadata = await run_in_threadpool(
            validate_media_content,
            file_path,
            file_type
        )

        print(
            "[SUCCESS] Media validation passed."
        )

        print("[INFO] Metadata:", metadata)

        # ==========================================
        # STEP 6: GENERATE FILE INFORMATION
        # ==========================================

        relative_path = file_path.relative_to(
            BASE_DIR
        )

        return {

            "file_name": original_name,

            "file_type": file_type,

            "file_path": relative_path.as_posix(),

            "file_hash": digest.hexdigest()
        }

    # ==============================================
    # ERROR HANDLING AND INVALID FILE CLEANUP
    # ==============================================

    except Exception:

        if file_path is not None:

            file_path.unlink(missing_ok=True)

            print(
                "[INFO] Rejected upload removed:",
                file_path.name
            )

        raise

    finally:

        await file.close()
