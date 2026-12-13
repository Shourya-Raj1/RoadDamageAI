
from pathlib import Path
from datetime import datetime
import sqlite3
import hashlib
import shutil

ROOT = Path(__file__).resolve().parent

DATABASE = ROOT / "backend" / "road_damage.db"

BACKUP = ROOT / "backup" / (
    "file_hash_" + datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )
)


def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            chunk = file.read(1024 * 1024)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def resolve_media_path(value):

    path = Path(value)

    if path.is_absolute():
        return path

    candidates = [
        ROOT / path,
        ROOT / "backend" / path
    ]

    for candidate in candidates:

        if candidate.is_file():
            return candidate

    return None


def main():

    print("===== FILE HASH MIGRATION =====")

    if not DATABASE.is_file():
        raise FileNotFoundError(DATABASE)

    BACKUP.mkdir(
        parents=True,
        exist_ok=True
    )

    # Safe SQLite backup

    with sqlite3.connect(DATABASE) as source:

        with sqlite3.connect(
            BACKUP / "road_damage.db"
        ) as destination:

            source.backup(destination)

    shutil.copy2(
        ROOT / "backend" / "models.py",
        BACKUP / "models.py"
    )

    print("Backup:", BACKUP)

    connection = sqlite3.connect(DATABASE)

    try:

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute("BEGIN IMMEDIATE")

        tables = [
            "media",
            "detections",
            "gps_records",
            "severity"
        ]

        before = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in tables
        }

        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(media)"
            )
        }

        if "file_hash" not in columns:

            connection.execute(
                """
                ALTER TABLE media
                ADD COLUMN file_hash VARCHAR(64)
                """
            )

            print("Added media.file_hash")

        else:

            print("file_hash already exists")

        records = connection.execute(
            """
            SELECT id, file_name, file_path
            FROM media
            WHERE file_hash IS NULL
            """
        ).fetchall()

        updated = 0
        missing = 0

        for media_id, name, value in records:

            path = resolve_media_path(value)

            if path is None or not path.is_file():

                print(
                    f"Media {media_id}: "
                    "File not available"
                )

                missing += 1

                continue

            file_hash = calculate_file_hash(path)

            connection.execute(
                """
                UPDATE media
                SET file_hash = ?
                WHERE id = ?
                """,
                (file_hash, media_id)
            )

            updated += 1

            print(
                f"Media {media_id}: "
                f"{file_hash[:16]}..."
            )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            ix_media_file_hash
            ON media(file_hash)
            """
        )

        after = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in tables
        }

        if before != after:

            raise RuntimeError(
                "Database row counts changed"
            )

        connection.commit()

        print("\n===== MIGRATION SUMMARY =====")

        print("Rows before:", before)
        print("Rows after:", after)

        print("Hashes generated:", updated)
        print("Unavailable files:", missing)

        print("ROW COUNTS PRESERVED")

        print(
            "FILE HASH DATABASE MIGRATION COMPLETED"
        )

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


if __name__ == "__main__":
    main()
