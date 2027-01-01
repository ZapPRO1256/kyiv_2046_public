"""Stable building keys, content hashes and conflict diffs."""

from __future__ import annotations

from typing import Any

from etl.models import BuildingRecord
from etl.utils import (
    canonical_json,
    clean_text,
    normalize_guid,
    sha256_text,
)


def stable_key(record: BuildingRecord) -> str:
    """Return a deterministic, stable key for a building.

    ``globalid`` is the preferred identifier: it is a unique UUID in the
    source layer and survives republishing better than the local ``objectid``.
    Business codes are not reliable enough on their own (``buildcode`` may be
    empty or duplicated, and ``addrcode`` is shared by several buildings), so
    they are only part of the deterministic fallback hash.
    """
    globalid = normalize_guid(record.globalid)
    if globalid:
        return f"bldg:gid:{globalid}"

    geometry_type = (record.geometry or {}).get("type") or ""
    material = "|".join(
        [
            clean_text(record.buildcode) or "",
            clean_text(record.addrcode) or "",
            clean_text(record.address) or "",
            clean_text(record.name) or "",
            f"{record.lat:.6f}",
            f"{record.lon:.6f}",
            geometry_type,
        ]
    )
    return "bldg:h:" + sha256_text(material)[:32]


def content_hash(record: BuildingRecord) -> str:
    """Hash all normalised content, including raw attributes and geometry."""
    return sha256_text(canonical_json(record.model_dump(mode="json")))


def diff_fields(left: BuildingRecord, right: BuildingRecord) -> list[str]:
    """Return the top-level model fields that differ between two records."""
    left_data: dict[str, Any] = left.model_dump(mode="json")
    right_data: dict[str, Any] = right.model_dump(mode="json")
    changed = [
        key
        for key in sorted(set(left_data) | set(right_data))
        if left_data.get(key) != right_data.get(key)
    ]
    return changed
