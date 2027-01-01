#!/usr/bin/env python3
"""Build the primary building fixture from the downloaded building layer.

The fixture is a deterministic 250-feature sample of the full Kyiv building
layer.  It deliberately includes all known edge cases of the layer:

* polygons whose centroid is outside the ETL bounds;
* non-integer ``floors`` values (ranges, lists, "підвал");
* rows sharing a duplicated ``buildcode``;
* the row with an empty ``buildcode``;

the rest is filled with evenly spaced rows across the layer.
"""

from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "fixtures" / "simulation" / "buildings" / "buildings.geojson.gz"
DEFAULT_FIXTURE = ROOT / "fixtures" / "sample_raw.json"
DEFAULT_META = ROOT / "fixtures" / "sample_raw.meta.json"
TARGET = 250
LAT_MIN, LAT_MAX = 50.2, 50.6
LON_MIN, LON_MAX = 30.2, 30.8


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"", "null", "none", "<null>", "na", "n/a", "-"}
    return False


def ring_centroid(ring: list[list[float]]) -> tuple[float, float, float]:
    area2 = 0.0
    sum_x = 0.0
    sum_y = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        cross = x1 * y2 - x2 * y1
        area2 += cross
        sum_x += (x1 + x2) * cross
        sum_y += (y1 + y2) * cross
    if area2 == 0:
        return 0.0, 0.0, 0.0
    return area2 / 2.0, sum_x / (3.0 * area2), sum_y / (3.0 * area2)


def geometry_centroid(geometry: dict[str, Any] | None) -> tuple[float, float] | None:
    if not geometry:
        return None
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if geometry_type == "Point":
        return float(coordinates[1]), float(coordinates[0])
    if geometry_type == "Polygon":
        _, center_x, center_y = ring_centroid(coordinates[0])
        return center_y, center_x
    if geometry_type == "MultiPolygon":
        total_area = 0.0
        sum_x = 0.0
        sum_y = 0.0
        for polygon in coordinates:
            area, center_x, center_y = ring_centroid(polygon[0])
            area = abs(area)
            total_area += area
            sum_x += center_x * area
            sum_y += center_y * area
        if total_area == 0:
            return None
        return sum_y / total_area, sum_x / total_area
    if geometry_type == "LineString":
        points = coordinates
        return (
            sum(point[1] for point in points) / len(points),
            sum(point[0] for point in points) / len(points),
        )
    return None


def build(source: Path, fixture_path: Path, meta_path: Path) -> None:
    with gzip.open(source, "rt", encoding="utf-8") as handle:
        collection = json.load(handle)
    features = collection["features"]

    centroids = [geometry_centroid(feature.get("geometry")) for feature in features]

    outside = {
        index + 1
        for index, centroid in enumerate(centroids)
        if centroid is None
        or not (LAT_MIN <= centroid[0] <= LAT_MAX and LON_MIN <= centroid[1] <= LON_MAX)
    }

    non_integer_floors: set[int] = set()
    for index, feature in enumerate(features):
        value = feature["properties"].get("floors")
        if is_empty(value):
            continue
        try:
            int(str(value).strip())
        except ValueError:
            non_integer_floors.add(index + 1)

    buildcodes: dict[str, list[int]] = collections.defaultdict(list)
    missing_buildcode: set[int] = set()
    for index, feature in enumerate(features):
        value = feature["properties"].get("buildcode")
        if is_empty(value):
            missing_buildcode.add(index + 1)
        else:
            buildcodes[str(value)].append(index + 1)

    duplicate_buildcode = {
        code: rows for code, rows in buildcodes.items() if len(rows) > 1
    }
    duplicate_buildcode_rows = {
        row for rows in duplicate_buildcode.values() for row in rows
    }

    anchors = outside | non_integer_floors | missing_buildcode | duplicate_buildcode_rows
    fill_count = TARGET - len(anchors)
    selected = set(anchors)
    if fill_count < 0:
        raise RuntimeError(f"Too many anchors: {len(anchors)} > {TARGET}")
    if fill_count > 0:
        step = (len(features) - 1) / (fill_count - 1) if fill_count > 1 else 0
        for position in range(fill_count):
            index = round(position * step) + 1
            while index in selected:
                index += 1
                if index > len(features):
                    index = 1
            selected.add(index)

    if len(selected) != TARGET:
        raise RuntimeError(f"Expected {TARGET} rows, got {len(selected)}")

    selected_indices = sorted(selected)
    fixture_features = [features[index - 1] for index in selected_indices]
    fixture = {"type": "FeatureCollection", "features": fixture_features}
    fixture_path.write_text(
        json.dumps(fixture, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    anchor_reasons: dict[int, list[str]] = collections.defaultdict(list)
    for index in sorted(outside):
        centroid = centroids[index - 1]
        anchor_reasons[index].append(
            f"centroid_outside_strict_bounds (lat={centroid[0]:.6f}, lon={centroid[1]:.6f})"
        )
    for index in sorted(non_integer_floors):
        value = features[index - 1]["properties"].get("floors")
        anchor_reasons[index].append(f"non_integer_floors ({value!r})")
    for code, rows in sorted(duplicate_buildcode.items()):
        for index in rows:
            anchor_reasons[index].append(f"duplicate_buildcode ({code})")
    for index in sorted(missing_buildcode):
        anchor_reasons[index].append("missing_buildcode")

    fixture_rows = {index: position for position, index in enumerate(selected_indices, start=1)}
    anchor_meta = [
        {
            "fixture_row": fixture_rows[index],
            "source_feature": index,
            "objectid": features[index - 1]["properties"].get("objectid"),
            "globalid": features[index - 1]["properties"].get("globalid"),
            "reasons": anchor_reasons[index],
        }
        for index in sorted(anchors)
    ]

    meta = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_file": str(source.relative_to(ROOT.parent.parent)).replace("\\", "/"),
        "source_file_sha256": sha256_file(source),
        "source_feature_count": len(features),
        "fixture_file": str(fixture_path.relative_to(ROOT.parent.parent)).replace("\\", "/"),
        "fixture_sha256": sha256_file(fixture_path),
        "fixture_bytes": fixture_path.stat().st_size,
        "fixture_feature_count": TARGET,
        "selection": (
            "All 5 features with centroid outside [50.2,50.6]x[30.2,30.8], all 28 "
            "features with non-integer floors, all 3 rows sharing the duplicated "
            "buildcode b0212062, the 1 row with empty buildcode; the remaining 213 "
            "rows are evenly spaced across the full layer, skipping anchors."
        ),
        "anchor_count": len(anchors),
        "fill_count": fill_count,
        "selected_source_features": selected_indices,
        "anchors": anchor_meta,
        "coordinate_reference": "EPSG:4326",
        "strict_bounds": {"lat": [LAT_MIN, LAT_MAX], "lon": [LON_MIN, LON_MAX]},
        "source_export_note": (
            "The source layer was exported from ArcGIS in WGS84 with "
            "geometryPrecision=6 (~0.1 m); the fixture inherits that export."
        ),
    }
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"source={len(features)} fixture={TARGET} anchors={len(anchors)} "
        f"fill={fill_count} sha256={meta['fixture_sha256']}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--meta", type=Path, default=DEFAULT_META)
    args = parser.parse_args()
    build(args.source, args.fixture, args.meta)


if __name__ == "__main__":
    main()
