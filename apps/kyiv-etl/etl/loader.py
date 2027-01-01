"""Input loaders for GeoJSON, JSON arrays and CSV."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any


class InputFormatError(Exception):
    """Raised when the whole input file cannot be parsed."""


def load_records(path: Path) -> tuple[str, list[tuple[int, Any]]]:
    """Return ``(format, [(row_number, raw_record), ...])``.

    Row numbers are 1-based positions among records (features, array elements
    or CSV data rows).  An empty or syntactically broken file raises
    :class:`InputFormatError` without producing partial records.
    """
    if not path.is_file():
        raise InputFormatError(f"Input file not found: {path}")

    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputFormatError(f"Input is not valid UTF-8: {exc}") from exc

    if not text.strip():
        raise InputFormatError("Input file is empty")

    suffix = path.suffix.lower()
    if suffix in {".json", ".geojson"}:
        return _load_json(text)
    if suffix == ".csv":
        return _load_csv(text)
    raise InputFormatError(f"Unsupported input extension: {suffix or '<none>'}")


def _load_json(text: str) -> tuple[str, list[tuple[int, Any]]]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputFormatError(f"Invalid JSON: {exc}") from exc

    if isinstance(payload, dict) and isinstance(payload.get("features"), list):
        records = payload["features"]
        input_format = "geojson"
    elif isinstance(payload, list):
        records = payload
        input_format = "json"
    else:
        raise InputFormatError(
            "Expected a JSON array or a GeoJSON FeatureCollection"
        )

    if not records:
        raise InputFormatError("Input contains no records")
    return input_format, list(enumerate(records, start=1))


def _load_csv(text: str) -> tuple[str, list[tuple[int, Any]]]:
    try:
        reader = csv.DictReader(io.StringIO(text), strict=True)
        if not reader.fieldnames:
            raise InputFormatError("CSV has no header row")
        records = []
        for row in reader:
            if None in row:
                row.pop(None)
            records.append(row)
    except csv.Error as exc:
        raise InputFormatError(f"Invalid CSV: {exc}") from exc

    if not records:
        raise InputFormatError("Input contains no records")
    return "csv", list(enumerate(records, start=1))
