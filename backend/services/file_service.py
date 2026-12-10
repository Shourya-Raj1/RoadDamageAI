
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile, HTTPException


BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"

IMAGE_DIR = UPLOAD_DIR / "images"
VIDEO_DIR = UPLOAD_DIR / "videos"

IMAGE_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_DIR.mkdir(parents=True, exist_ok=True)


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov"}

MAX_IMAGE_SIZE = 20 * 1024 * 1024

MAX_VIDEO_SIZE = 200 * 1024 * 1024


async def save_uploaded_file(file: UploadFile):

    original_name = Path(file.filename or "").name

    extension = Path(original_name).suffix.lower()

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

    unique_name = f"{uuid4().hex}{extension}"

    file_path = destination / unique_name

    total_size = 0

    try:

        with open(file_path, "wb") as buffer:

            while chunk := await file.read(1024 * 1024):

                total_size += len(chunk)

                if total_size > max_size:
                    raise HTTPException(
                        status_code=413,
                        detail="File size exceeds allowed limit"
                    )

                buffer.write(chunk)

        if total_size == 0:

            raise HTTPException(
                status_code=400,
                detail="Empty file"
            )

    except Exception:

        file_path.unlink(missing_ok=True)

        raise

    finally:

        await file.close()

    relative_path = file_path.relative_to(BASE_DIR)

    return {
        "file_name": original_name,
        "file_type": file_type,
        "file_path": relative_path.as_posix()
    }
