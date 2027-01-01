"""SQLite schema and idempotent UPSERT for normalised buildings."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from etl.models import BuildingRecord
from etl.utils import canonical_json, utc_now

TABLE = "buildings"

CONTENT_COLUMNS = [
    "object_type",
    "objectid",
    "globalid",
    "buildcode",
    "addrcode",
    "name",
    "name_short",
    "address",
    "district",
    "floors",
    "floors_raw",
    "area",
    "group_name",
    "class_name",
    "building_class",
    "condition",
    "material",
    "fire_resistance",
    "characteristic",
    "street_name",
    "street_type",
    "num_addr",
    "prefix_addr",
    "addrnumbt",
    "nametopo",
    "lat",
    "lon",
    "geometry_json",
    "attributes_json",
    "content_hash",
]

CREATE_TABLE = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    key TEXT PRIMARY KEY,
    object_type TEXT NOT NULL,
    objectid INTEGER,
    globalid TEXT,
    buildcode TEXT,
    addrcode TEXT,
    name TEXT,
    name_short TEXT,
    address TEXT,
    district TEXT,
    floors REAL,
    floors_raw TEXT,
    area REAL,
    group_name TEXT,
    class_name TEXT,
    building_class INTEGER,
    condition INTEGER,
    material INTEGER,
    fire_resistance INTEGER,
    characteristic TEXT,
    street_name TEXT,
    street_type TEXT,
    num_addr TEXT,
    prefix_addr TEXT,
    addrnumbt TEXT,
    nametopo TEXT,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    geometry_json TEXT,
    attributes_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    last_row INTEGER NOT NULL
)
"""

CREATE_INDEXES = [
    f"CREATE INDEX IF NOT EXISTS idx_{TABLE}_globalid ON {TABLE}(globalid)",
    f"CREATE INDEX IF NOT EXISTS idx_{TABLE}_buildcode ON {TABLE}(buildcode)",
]


def connect(db_path: str | Path) -> sqlite3.Connection:
    db_text = str(db_path)
    if db_text != ":memory:":
        Path(db_text).parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(db_text)


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(CREATE_TABLE)
    for statement in CREATE_INDEXES:
        conn.execute(statement)
    conn.commit()


def _row_values(
    key: str,
    row_number: int,
    record: BuildingRecord,
    content_hash: str,
    timestamp: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "key": key,
        "object_type": record.object_type,
        "objectid": record.objectid,
        "globalid": record.globalid,
        "buildcode": record.buildcode,
        "addrcode": record.addrcode,
        "name": record.name,
        "name_short": record.name_short,
        "address": record.address,
        "district": record.district,
        "floors": record.floors,
        "floors_raw": record.floors_raw,
        "area": record.area,
        "group_name": record.group_name,
        "class_name": record.class_name,
        "building_class": record.building_class,
        "condition": record.condition,
        "material": record.material,
        "fire_resistance": record.fire_resistance,
        "characteristic": record.characteristic,
        "street_name": record.street_name,
        "street_type": record.street_type,
        "num_addr": record.num_addr,
        "prefix_addr": record.prefix_addr,
        "addrnumbt": record.addrnumbt,
        "nametopo": record.nametopo,
        "lat": record.lat,
        "lon": record.lon,
        "geometry_json": (
            canonical_json(record.geometry) if record.geometry is not None else None
        ),
        "attributes_json": canonical_json(record.attributes),
        "content_hash": content_hash,
        "first_seen_at": timestamp,
        "last_seen_at": timestamp,
        "last_row": row_number,
    }
    return values


def upsert_records(
    conn: sqlite3.Connection,
    records: Iterable[tuple[str, int, BuildingRecord, str]],
) -> tuple[int, int, int]:
    """UPSERT final records and return ``(inserted, updated, unchanged)``."""
    insert_columns = ["key", *CONTENT_COLUMNS, "first_seen_at", "last_seen_at", "last_row"]
    insert_sql = (
        f"INSERT INTO {TABLE} ({', '.join(insert_columns)}) "
        f"VALUES ({', '.join(':' + column for column in insert_columns)})"
    )
    update_columns = [*CONTENT_COLUMNS, "last_seen_at", "last_row"]
    update_sql = (
        f"UPDATE {TABLE} SET "
        + ", ".join(f"{column} = :{column}" for column in update_columns)
        + " WHERE key = :key"
    )
    unchanged_sql = (
        f"UPDATE {TABLE} SET last_seen_at = :last_seen_at, last_row = :last_row "
        "WHERE key = :key"
    )

    inserted = 0
    updated = 0
    unchanged = 0
    timestamp = utc_now()

    with conn:
        for key, row_number, record, content_hash in records:
            values = _row_values(key, row_number, record, content_hash, timestamp)
            existing = conn.execute(
                f"SELECT content_hash FROM {TABLE} WHERE key = ?",
                (key,),
            ).fetchone()
            if existing is None:
                conn.execute(insert_sql, values)
                inserted += 1
            elif existing[0] != content_hash:
                conn.execute(update_sql, values)
                updated += 1
            else:
                conn.execute(
                    unchanged_sql,
                    {
                        "key": key,
                        "last_seen_at": timestamp,
                        "last_row": row_number,
                    },
                )
                unchanged += 1
    return inserted, updated, unchanged
