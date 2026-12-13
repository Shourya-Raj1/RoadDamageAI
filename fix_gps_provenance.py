"""Run from RoadDamageAI project root with FastAPI stopped.
Backs up the existing database and patches the known backend files.
"""
from pathlib import Path
from datetime import datetime
import sqlite3
import shutil

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'backend' / 'road_damage.db'


def change(text, old, new, label, count=1):
    # Idempotent: new anchors include the old anchor in some cases.
    if text.count(new) == count:
        return text
    if text.count(old) != count:
        raise RuntimeError(f'Unexpected source in {label}; no changes applied. Inspect this file before retrying.')
    return text.replace(old, new)


def prepare():
    files = {}
    def read(name):
        path = ROOT / name
        return path.read_text(encoding='utf-8-sig')
    def patch(name, pairs):
        s = read(name)
        for old, new, *rest in pairs:
            s = change(s, old, new, name, rest[0] if rest else 1)
        compile(s, name, 'exec')
        files[name] = s

    patch('backend/models.py', [
        ('ForeignKey, DateTime, JSON', 'ForeignKey, DateTime, JSON, Boolean'),
        ('    longitude = Column(Float, nullable=True)\n',
         '    longitude = Column(Float, nullable=True)\n\n    track_id = Column(Integer, nullable=True)\n    gps_source = Column(String, nullable=False, default="unknown", server_default="unknown")\n    location_verified = Column(Boolean, nullable=False, default=False, server_default="0")\n'),
        ('    accuracy = Column(Float, nullable=True)\n',
         '    accuracy = Column(Float, nullable=True)\n\n    gps_source = Column(String, nullable=False, default="unknown", server_default="unknown")\n    location_verified = Column(Boolean, nullable=False, default=False, server_default="0")\n'),
    ])
    patch('backend/schemas.py', [
        ('    frame_timestamp: float = Field(default=0.0, ge=0)\n',
         '    frame_timestamp: float = Field(default=0.0, ge=0)\n\n    track_id: Optional[int] = Field(default=None, ge=1)\n'),
        ('class DetectionResponse(DetectionCreate):\n',
         'class DetectionResponse(DetectionCreate):\n\n    gps_source: Literal["real", "simulated", "unknown"]\n    location_verified: bool\n'),
        ('class GPSCreate(BaseModel):\n',
         'class GPSCreate(BaseModel):\n\n    gps_source: Literal["real", "simulated", "unknown"] = "unknown"\n'),
        ('class GPSResponse(GPSCreate):\n',
         'class GPSResponse(GPSCreate):\n\n    location_verified: bool\n'),
        ('class GPSSynchronize(BaseModel):\n',
         'class GPSSynchronize(BaseModel):\n\n    gps_source: Literal["real", "simulated", "unknown"] = "real"\n'),
    ])
    patch('backend/routes/gps.py', [
        ('        models.GPSRecord.media_id == detection.media_id\n',
         '        models.GPSRecord.media_id == detection.media_id,\n        models.GPSRecord.gps_source == data.gps_source\n'),
        ('    detection.longitude = result["longitude"]\n',
         '    detection.longitude = result["longitude"]\n\n    detection.gps_source = data.gps_source\n    # A timestamp match is not independent location verification.\n    detection.location_verified = False\n'),
        ('        "damage_type": detection.damage_type,\n',
         '        "damage_type": detection.damage_type,\n        "gps_source": detection.gps_source,\n        "location_verified": detection.location_verified,\n'),
    ])
    patch('backend/routes/geo_map.py', [
        ('    ] = None,\n    db: Session = Depends(get_db)',
         '    ] = None,\n    db: Session = Depends(get_db),\n    gps_source: Literal["real", "simulated"] = "real"'),
        ('def get_map_statistics(\n    db: Session = Depends(get_db)',
         'def get_map_statistics(\n    db: Session = Depends(get_db),\n    gps_source: Literal["real", "simulated"] = "real"'),
        ('        models.Detection.latitude.isnot(None),\n',
         '        models.Detection.gps_source == gps_source,\n        models.Detection.latitude.isnot(None),\n', 2),
        ('                "confidence": detection.confidence,\n',
         '                "confidence": detection.confidence,\n                "track_id": detection.track_id,\n                "gps_source": detection.gps_source,\n                "location_verified": detection.location_verified,\n                "location_note": ("SIMULATED - NOT A REAL DAMAGE LOCATION"\n                                  if gps_source == "simulated" else\n                                  "Recorded GPS; exact damage location not independently verified"\n                                  if not detection.location_verified else "Independently verified"),\n'),
        ('        "type": "FeatureCollection",\n',
         '        "type": "FeatureCollection",\n        "gps_source": gps_source,\n        "is_demo": gps_source == "simulated",\n        "warning": "SIMULATED LOCATIONS ONLY" if gps_source == "simulated" else None,\n'),
        ('    statistics = {\n',
         '    statistics = {\n        "gps_source": gps_source,\n        "is_demo": gps_source == "simulated",\n        "warning": "SIMULATED LOCATIONS ONLY" if gps_source == "simulated" else None,\n'),
    ])
    return files


COLUMNS = {
    'detections': {
        'track_id': 'INTEGER',
        'gps_source': "TEXT NOT NULL DEFAULT 'unknown' CHECK (gps_source IN ('real','simulated','unknown'))",
        'location_verified': 'BOOLEAN NOT NULL DEFAULT 0 CHECK (location_verified IN (0,1))',
    },
    'gps_records': {
        'gps_source': "TEXT NOT NULL DEFAULT 'unknown' CHECK (gps_source IN ('real','simulated','unknown'))",
        'location_verified': 'BOOLEAN NOT NULL DEFAULT 0 CHECK (location_verified IN (0,1))',
    },
}


def counts(conn):
    return {t: conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
            for t in ('media','detections','gps_records','severity')}


def main():
    if not DB.is_file():
        raise FileNotFoundError(f'Existing database not found: {DB}')
    files = prepare()  # All source anchors checked before making changes.
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup = ROOT / 'backup' / f'gps_provenance_{stamp}'
    backup.mkdir(parents=True)
    for name in files:
        target = backup / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    conn = sqlite3.connect(DB, timeout=5)
    try:
        with sqlite3.connect(backup / 'road_damage.db') as dest:
            conn.backup(dest)
        print('Backup:', backup)
        conn.execute('PRAGMA foreign_keys=ON')
        before = counts(conn)
        conn.execute('BEGIN IMMEDIATE')
        for table, columns in COLUMNS.items():
            existing = {row[1] for row in conn.execute(f'PRAGMA table_info({table})')}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}')
                    print(f'Added {table}.{name}')
                else:
                    print(f'Already exists: {table}.{name}')
        after = counts(conn)
        if before != after:
            raise RuntimeError('Row count changed unexpectedly')
        # Verify source files compile before writing; restore originals if a write fails.
        try:
            for name, content in files.items():
                (ROOT / name).write_text(content, encoding='utf-8')
            conn.commit()
        except BaseException:
            for name in files:
                shutil.copy2(backup / name, ROOT / name)
            raise
        print('Rows before:', before)
        print('Rows after: ', after)
        for table in COLUMNS:
            print(table, 'GPS sources:', conn.execute(
                f'SELECT gps_source, COUNT(*) FROM {table} GROUP BY gps_source').fetchall())
        print('ROW COUNTS PRESERVED')
        print('GPS PROVENANCE MIGRATION COMPLETED')
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    main()
