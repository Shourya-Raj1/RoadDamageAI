
from pathlib import Path

from backend.database import SessionLocal

from backend.models import (
    Media,
    Detection,
    GPSRecord,
    Severity
)

from backend.services.file_service import (
    calculate_file_hash,
    resolve_registered_file
)


BASE_DIR = Path(__file__).resolve().parents[1]

UPLOAD_DIR = (BASE_DIR / "uploads").resolve()

TARGET_MEDIA_ID = 7

TARGET_FILE_NAME = "corrupted_test.mp4"


def main():

    print("\n===== ROADDAMAGEAI DATABASE CLEANUP =====")

    with SessionLocal() as db:

        media = db.get(Media, TARGET_MEDIA_ID)

        if media is None:

            print("Test record already removed.")
            return

        print("\n===== TARGET RECORD =====")

        print("Media ID:", media.id)

        print("File name:", media.file_name)

        print("Processing mode:", media.processing_mode)

        print("File path:", media.file_path)

        # Safety checks

        if (
            media.file_name != TARGET_FILE_NAME
            or media.processing_mode != "unprocessed"
        ):

            print("ABORTED: Unexpected media record.")
            return

        detection_count = (
            db.query(Detection)
            .filter_by(media_id=media.id)
            .count()
        )

        gps_count = (
            db.query(GPSRecord)
            .filter_by(media_id=media.id)
            .count()
        )

        print("Related detections:", detection_count)

        print("Related GPS records:", gps_count)

        if detection_count > 0 or gps_count > 0:

            print("ABORTED: Related records exist.")
            return

        path = (
            BASE_DIR / media.file_path
        ).resolve()

        if not path.is_relative_to(UPLOAD_DIR):

            print("ABORTED: File outside uploads.")
            return

        other_records = (
            db.query(Media)
            .filter(Media.id != media.id)
            .all()
        )

        for other in other_records:

            other_path = (
                BASE_DIR / other.file_path
            ).resolve()

            if other_path == path:

                print("ABORTED: File shared by another record.")
                return

        if path.is_file():

            test_file = (
                BASE_DIR / "samples" / TARGET_FILE_NAME
            )

            if not test_file.is_file():

                print("ABORTED: Original test file missing.")
                return

            if calculate_file_hash(path) != calculate_file_hash(test_file):

                print("ABORTED: Test file hash mismatch.")
                return

        confirmation = input(
            "\nDelete only corrupted Media ID 7? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":

            print("Cleanup cancelled.")
            return

        try:

            db.delete(media)

            db.commit()

            print("\n[SUCCESS] Corrupted database record removed.")

        except Exception:

            db.rollback()

            raise

        if path.is_file():

            try:

                path.unlink()

                print("[SUCCESS] Corrupted uploaded file removed.")

            except OSError as exc:

                print("[WARNING] File cleanup failed:", exc)

        else:

            print("Uploaded file already absent.")

        print("\n===== UPDATED DATABASE COUNTS =====")

        print("Media:", db.query(Media).count())

        print("Detections:", db.query(Detection).count())

        print("GPS Records:", db.query(GPSRecord).count())

        print("Severity Records:", db.query(Severity).count())

        print("\n===== CLEANUP COMPLETED =====")


if __name__ == "__main__":

    main()
