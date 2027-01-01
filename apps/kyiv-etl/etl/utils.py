"""Small text, hashing and value-normalisation helpers."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

EMPTY_TOKENS = {"", "null", "none", "<null>", "na", "n/a", "-"}
GUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def is_empty(value: Any) -> bool:
    """Return True for ``None`` and the usual string sentinels."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in EMPTY_TOKENS
    return False


def clean_text(value: Any) -> str | None:
    """Strip, collapse whitespace and map empty sentinels to ``None``."""
    if value is None:
        return None
    text = " ".join(str(value).split())
    if text.lower() in EMPTY_TOKENS:
        return None
    return text


def join_parts(*parts: Any) -> str | None:
    """Join non-empty address parts with single spaces."""
    values = [clean_text(part) for part in parts]
    values = [value for value in values if value]
    return " ".join(values) if values else None


def normalize_guid(value: Any) -> str | None:
    """Normalise an ArcGIS GlobalID to lowercase UUID form."""
    if value is None:
        return None
    text = str(value).strip().strip("{}").lower()
    return text if GUID_RE.match(text) else None


def parse_floors(value: Any) -> float | None:
    """Normalise dirty floor values.

    Simple numbers are kept.  Range/list values such as ``"1-2-4"``,
    ``"9,16"`` or ``"2;3"`` are normalised to the largest number.  Values with
    no number (for example ``"підвал"``) become ``None``.  The original value
    is always kept in ``attributes`` and ``floors_raw``.
    """
    if is_empty(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    numbers = [float(match) for match in NUMBER_RE.findall(str(value))]
    return max(numbers) if numbers else None


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    """Deterministic JSON used for content hashing."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
