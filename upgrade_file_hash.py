from pathlib import Path
from datetime import datetime
import sqlite3
import shutil

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'backend/road_damage.db'


def replace(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('Unexpected source layout: ' + old[:100])
    return text.replace(old, new, 1)


def build_updates():
    files = ['backend/models.py', 'backend/schemas.py', 'backend/services/file_service.py', 'backend/routes/upload.py', 'backend/routes/media.py', 'scripts/integrate_database.py']
    s = {p: (ROOT/p).read_text(encoding='utf-8-sig') for p in files}
    p = files[0]
    s[p] = replace(s[p], 'ForeignKey, DateTime, JSON, Boolean', 'ForeignKey, DateTime, JSON, Boolean, Index')
    s[p] = replace(s[p], '    __tablename__ = "media"', '''    __tablename__ = "media"
    __table_args__ = (
        Index("uq_media_hash_mode", "file_hash", "processing_mode", unique=True),
    )''')
    s[p] = replace(s[p], '    file_path = Column(String, nullable=False)', '''    file_path = Column(String, nullable=False)
    file_hash = Column(String(64), nullable=True)
    processing_mode = Column(String, nullable=False, default="unknown", server_default="unknown")''')
    p = files[1]
    s[p] = replace(s[p], 'class MediaResponse(MediaCreate):', '''class MediaResponse(MediaCreate):

    file_hash: Optional[str] = None
    processing_mode: Literal["unknown", "unprocessed", "real", "simulated"] = "unknown"''')
    p = files[2]
    s[p] = replace(s[p], 'from uuid import uuid4', 'from uuid import uuid4\nimport hashlib')
    s[p] = replace(s[p], 'async def save_uploaded_file(file: UploadFile):', '''def calculate_file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_registered_file(value):
    path = (BASE_DIR / value).resolve()
    allowed = [(BASE_DIR / name).resolve() for name in ("uploads", "samples")]
    if not any(path.is_relative_to(folder) for folder in allowed):
        raise HTTPException(status_code=400, detail="File must be inside uploads or samples")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    return path


async def save_uploaded_file(file: UploadFile):''')
    s[p] = replace(s[p], '    total_size = 0', '    total_size = 0\n    digest = hashlib.sha256()')
    s[p] = replace(s[p], '                buffer.write(chunk)', '                buffer.write(chunk)\n                digest.update(chunk)')
    s[p] = replace(s[p], '"file_path": relative_path.as_posix()', '"file_path": relative_path.as_posix(),\n        "file_hash": digest.hexdigest()')
    p = files[3]
    s[p] = '''from fastapi import APIRouter, UploadFile, File, Depends, Response, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.database import get_db
from backend import models
from backend.services.file_service import save_uploaded_file, BASE_DIR

router = APIRouter(prefix="/upload", tags=["File Upload"])


def find_existing(db, digest):
    rows = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).all()
    # Reuse existing content only when its stored file still exists.
    for row in rows:
        if (BASE_DIR / row.file_path).is_file():
            return row
    return None


def payload(media, duplicate):
    return {
        "message": "Identical file already registered" if duplicate else "File uploaded successfully",
        "duplicate": duplicate,
        "media_id": media.id,
        "file_name": media.file_name,
        "file_type": media.file_type,
        "file_path": media.file_path,
        "file_hash": media.file_hash,
        "processing_mode": media.processing_mode,
        "file_url": f"/{media.file_path}" if media.file_path.startswith("uploads/") else None,
        "uploaded_at": media.uploaded_at,
    }


@router.post("/", status_code=201)
async def upload_file(response: Response, file: UploadFile = File(...), db: Session = Depends(get_db)):
    data = await save_uploaded_file(file)
    path = BASE_DIR / data["file_path"]
    try:
        existing = find_existing(db, data["file_hash"])
        if existing:
            path.unlink(missing_ok=True)
            response.status_code = 200
            return payload(existing, True)
        media = models.Media(**data, processing_mode="unprocessed")
        db.add(media)
        db.commit()
    except IntegrityError:
        db.rollback()
        path.unlink(missing_ok=True)
        existing = find_existing(db, data["file_hash"])
        if existing:
            response.status_code = 200
            return payload(existing, True)
        raise HTTPException(status_code=409, detail="Existing media registration conflicts; check stored file")
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    db.refresh(media)
    return payload(media, False)
'''
    p = files[4]
    s[p] = replace(s[p], 'from backend import models, schemas', '''from backend import models, schemas
from sqlalchemy.exc import IntegrityError
from backend.services.file_service import BASE_DIR, resolve_registered_file, calculate_file_hash, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS''')
    s[p] = replace(s[p], '''    media = models.Media(**data.model_dump())

    db.add(media)
    db.commit()
    db.refresh(media)

    return media''', '''    path = resolve_registered_file(data.file_path)
    extension = path.suffix.lower()
    allowed = IMAGE_EXTENSIONS if data.file_type == "image" else VIDEO_EXTENSIONS
    if extension not in allowed or path.stat().st_size == 0:
        raise HTTPException(status_code=400, detail="Invalid media file")
    digest = calculate_file_hash(path)
    existing = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).first()
    if existing:
        return existing
    media = models.Media(file_name=data.file_name, file_type=data.file_type,
                         file_path=path.relative_to(BASE_DIR).as_posix(),
                         file_hash=digest, processing_mode="unprocessed")
    try:
        db.add(media)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).first()
        if existing:
            return existing
        raise
    db.refresh(media)
    return media''')
    p = files[5]
    s[p] = replace(s[p], 'from backend.database import Base, engine, SessionLocal', 'from backend.database import Base, engine, SessionLocal\nfrom backend.services.file_service import calculate_file_hash')
    s[p] = replace(s[p], '    video_path = ROOT / "samples" / source_video', '''    if Path(source_video).name != source_video:
        raise ValueError("Invalid source video filename")
    video_path = ROOT / "samples" / source_video''')
    s[p] = replace(s[p], '''    existing = db.query(models.Media).filter(
        models.Media.file_name == demo_name
    ).first()''', '''    digest = calculate_file_hash(video_path)
    existing = db.query(models.Media).filter(
        models.Media.file_hash == digest,
        models.Media.processing_mode == "simulated"
    ).first()''')
    s[p] = replace(s[p], 'print("Report already imported")', 'print("DUPLICATE CONTENT: simulated report already imported")')
    s[p] = replace(s[p], '        file_path=str(video_path)', '        file_path=str(video_path),\n        file_hash=digest,\n        processing_mode="simulated"')
    for path, code in s.items():
        compile(code, path, 'exec')
    return s


def main():
    if not DB.is_file():
        raise FileNotFoundError(DB)
    # Refuse to overwrite unexpected edits or a previously upgraded project.
    updates = build_updates()
    backup = ROOT/'backup'/('hash_backend_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    backup.mkdir(parents=True)
    for name in updates:
        target = backup/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/name, target)
    with sqlite3.connect(DB) as src, sqlite3.connect(backup/'road_damage.db') as dst:
        src.backup(dst)
    print('Backup:', backup)
    con = sqlite3.connect(DB)
    changed = []
    try:
        con.execute('BEGIN IMMEDIATE')
        tables = ('media','detections','gps_records','severity')
        before = {t: con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tables}
        cols = {row[1] for row in con.execute('PRAGMA table_info(media)')}
        if 'file_hash' not in cols:
            raise RuntimeError('Run file hash migration first')
        if 'processing_mode' not in cols:
            con.execute("ALTER TABLE media ADD COLUMN processing_mode TEXT NOT NULL DEFAULT 'unknown'")
        # Only classify legacy demo rows with both the explicit label and simulated GPS records.
        con.execute('''UPDATE media SET processing_mode='simulated'
            WHERE processing_mode='unknown' AND file_name LIKE '[SIMULATED] %'
              AND EXISTS (SELECT 1 FROM gps_records g WHERE g.media_id=media.id AND g.gps_source='simulated')
              AND NOT EXISTS (SELECT 1 FROM gps_records g WHERE g.media_id=media.id AND g.gps_source!='simulated')''')
        con.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_media_hash_mode ON media(file_hash, processing_mode)')
        after = {t: con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tables}
        if before != after:
            raise RuntimeError('Row count changed')
        if con.execute('PRAGMA foreign_key_check').fetchone():
            raise RuntimeError('Foreign key check failed')
        for name, code in updates.items():
            changed.append(name)
            (ROOT/name).write_text(code, encoding='utf-8')
            print('Updated:', name)
        con.commit()
        print('Rows before:', before)
        print('Rows after:', after)
        print('Media hash/mode:', con.execute('SELECT id, substr(file_hash,1,16), processing_mode FROM media ORDER BY id').fetchall())
        print('HASH BACKEND UPGRADE COMPLETED')
    except Exception:
        con.rollback()
        for name in changed:
            shutil.copy2(backup/name, ROOT/name)
        raise
    finally:
        con.close()


if __name__ == '__main__':
    main()
