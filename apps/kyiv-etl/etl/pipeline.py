"""Validation, conflict resolution, idempotent UPSERT and reports."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from etl.db import connect, init_db, upsert_records
from etl.keys import content_hash, diff_fields, stable_key
from etl.loader import InputFormatError, load_records
from etl.models import BuildingRecord
from etl.utils import utc_now


@dataclass
class RunResult:
    exit_code: int
    summary: dict[str, Any]
    rejected: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]


def write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for error in exc.errors():
        location = error.get("loc") or ()
        errors.append(
            {
                "loc": ".".join(str(part) for part in location) or "record",
                "msg": str(error.get("msg", "")),
                "type": str(error.get("type", "")),
            }
        )
    return errors


def _raw_identifiers(raw: Any) -> dict[str, Any]:
    data = raw
    if isinstance(raw, dict) and isinstance(raw.get("properties"), dict):
        data = raw["properties"]
    if not isinstance(data, dict):
        return {"objectid": None, "globalid": None}
    return {
        "objectid": data.get("objectid"),
        "globalid": data.get("globalid"),
    }


def _base_summary(input_path: Path, db_path: Path) -> dict[str, Any]:
    return {
        "input": str(input_path),
        "db": str(db_path),
        "generated_at": utc_now(),
        "input_format": None,
        "total": 0,
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
        "rejected": 0,
        "conflicts": 0,
        "duplicates": 0,
        "business_key_collisions": 0,
        "unique_valid_keys": 0,
        "error": None,
    }


def _write_reports(
    output_dir: Path,
    summary: dict[str, Any],
    rejected: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
) -> None:
    write_json(output_dir / "rejected.json", rejected)
    write_json(output_dir / "conflicts.json", conflicts)
    write_json(output_dir / "summary.json", summary)


def run_pipeline(
    input_path: Path,
    db_path: Path,
    output_dir: Path,
) -> RunResult:
    """Run the full ETL.

    Conflict policy is explicit **last-wins per stable key**: a later row with
    the same key replaces the earlier one, and every non-identical replacement
    is recorded in ``conflicts.json``.  Identical duplicates are collapsed and
    counted separately.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = _base_summary(input_path, db_path)

    try:
        input_format, records = load_records(input_path)
    except InputFormatError as exc:
        summary["error"] = str(exc)
        rejected = [
            {
                "row": None,
                "objectid": None,
                "globalid": None,
                "errors": [
                    {
                        "loc": "file",
                        "msg": str(exc),
                        "type": "input_format",
                    }
                ],
            }
        ]
        _write_reports(output_dir, summary, rejected, [])
        return RunResult(2, summary, rejected, [])

    summary["input_format"] = input_format
    summary["total"] = len(records)

    valid: list[tuple[int, BuildingRecord, str, str]] = []
    rejected: list[dict[str, Any]] = []

    for row_number, raw in records:
        try:
            record = BuildingRecord.model_validate(raw)
        except ValidationError as exc:
            identifiers = _raw_identifiers(raw)
            rejected.append(
                {
                    "row": row_number,
                    "objectid": identifiers["objectid"],
                    "globalid": identifiers["globalid"],
                    "errors": _validation_errors(exc),
                }
            )
            continue
        valid.append(
            (
                row_number,
                record,
                stable_key(record),
                content_hash(record),
            )
        )

    final: dict[str, tuple[int, BuildingRecord, str]] = {}
    rows_by_key: dict[str, list[int]] = defaultdict(list)
    conflict_events: list[dict[str, Any]] = []
    conflict_keys: set[str] = set()
    duplicates = 0

    for row_number, record, key, digest in valid:
        rows_by_key[key].append(row_number)
        if key not in final:
            final[key] = (row_number, record, digest)
            continue

        previous_row, previous_record, previous_digest = final[key]
        if previous_digest == digest:
            duplicates += 1
            final[key] = (row_number, record, digest)
            continue

        conflict_events.append(
            {
                "type": "stable_key",
                "key": key,
                "rows": list(rows_by_key[key]),
                "previous_row": previous_row,
                "winner_row": row_number,
                "changed_fields": diff_fields(previous_record, record),
            }
        )
        conflict_keys.add(key)
        final[key] = (row_number, record, digest)

    buildcode_groups: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for row_number, record, key, _ in valid:
        if record.buildcode:
            buildcode_groups[record.buildcode].append((row_number, key))

    business_key_collisions: list[dict[str, Any]] = []
    for code, items in sorted(buildcode_groups.items()):
        keys = {key for _, key in items}
        if len(keys) > 1:
            business_key_collisions.append(
                {
                    "type": "business_key_collision",
                    "field": "buildcode",
                    "value": code,
                    "rows": [row for row, _ in items],
                    "stable_keys": sorted(keys),
                }
            )

    conflicts = [*conflict_events, *business_key_collisions]

    conn = connect(db_path)
    try:
        init_db(conn)
        inserted, updated, unchanged = upsert_records(
            conn,
            [
                (key, row_number, record, digest)
                for key, (row_number, record, digest) in final.items()
            ],
        )
    finally:
        conn.close()

    summary.update(
        {
            "inserted": inserted,
            "updated": updated,
            "unchanged": unchanged,
            "rejected": len(rejected),
            "conflicts": len(conflict_keys),
            "duplicates": duplicates,
            "business_key_collisions": len(business_key_collisions),
            "unique_valid_keys": len(final),
        }
    )
    _write_reports(output_dir, summary, rejected, conflicts)
    return RunResult(0, summary, rejected, conflicts)
