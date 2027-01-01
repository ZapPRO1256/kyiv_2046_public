#!/usr/bin/env python3
"""Build a small unified, multi-source GeoJSON slice for future simulations.

The slice has one common feature schema and is derived from the raw simulation
pack.  It is intentionally *not* the ETL fixture; ``fixtures/sample_raw.json``
stays a raw building slice.  This file is a convenience artifact for future
simulation work.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SIM_ROOT = ROOT / "fixtures" / "simulation"
DEFAULT_OUTPUT = ROOT / "fixtures" / "unified_sample.json"
DEFAULT_META = ROOT / "fixtures" / "unified_sample.meta.json"

TARGETS = {
    "buildings": 160,
    "shelters": 30,
    "transport_stops": 30,
    "playgrounds_sport": 10,
    "public_toilets": 10,
    "waste_containers": 10,
}

LAT_MIN, LAT_MAX = 50.2, 50.6
LON_MIN, LON_MAX = 30.2, 30.8

GUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    if text.lower() in {"", "null", "none", "<null>", "na", "n/a", "-"}:
        return None
    return text


def normalize_guid(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().strip("{}").lower()
    return text if GUID_RE.match(text) else None


def join_parts(*parts: Any) -> str | None:
    values = [clean_text(part) for part in parts]
    values = [value for value in values if value]
    return " ".join(values) if values else None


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
    return None


def pick_evenly(items: list[Any], count: int) -> list[Any]:
    if count >= len(items):
        return list(items)
    positions: set[int] = set()
    step = (len(items) - 1) / (count - 1) if count > 1 else 0
    for index in range(count):
        position = round(index * step)
        while position in positions:
            position += 1
            if position >= len(items):
                position = 0
        positions.add(position)
    return [items[index] for index in sorted(positions)]


def point_geometry(lon: float, lat: float) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [lon, lat]}


def common_properties(
    *,
    uid: str,
    source: str,
    source_id: Any,
    object_type: str,
    name: str | None,
    address: str | None,
    district: str | None,
    lat: float,
    lon: float,
    attributes: dict[str, Any],
) -> dict[str, Any]:
    return {
        "uid": uid,
        "source": source,
        "source_id": source_id,
        "object_type": object_type,
        "name": name,
        "address": address,
        "district": district,
        "lat": lat,
        "lon": lon,
        "coord_status": (
            "ok"
            if LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX
            else "outside_strict_bounds"
        ),
        "attributes": attributes,
    }


def build(
    sim_root: Path,
    output_path: Path,
    meta_path: Path,
) -> None:
    with gzip.open(
        sim_root / "buildings" / "buildings.geojson.gz",
        "rt",
        encoding="utf-8",
    ) as handle:
        building_features = json.load(handle)["features"]
    with gzip.open(
        sim_root / "safety" / "shelters.geojson.gz",
        "rt",
        encoding="utf-8",
    ) as handle:
        shelter_features = json.load(handle)["features"]
    with gzip.open(
        sim_root / "transport" / "stops.json.gz",
        "rt",
        encoding="utf-8",
    ) as handle:
        stops = json.load(handle)
    with (sim_root / "amenities" / "playgrounds_sport.json").open(
        encoding="utf-8"
    ) as handle:
        playgrounds = json.load(handle)
    with (sim_root / "amenities" / "public_toilets.csv").open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        toilets = list(csv.DictReader(handle))
    with gzip.open(
        sim_root / "amenities" / "waste_containers.csv.gz",
        "rt",
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        containers = list(csv.DictReader(handle))

    features: list[dict[str, Any]] = []

    for feature in pick_evenly(building_features, TARGETS["buildings"]):
        properties = feature["properties"]
        centroid = geometry_centroid(feature.get("geometry"))
        if centroid is None:
            continue
        lat, lon = centroid
        globalid = normalize_guid(properties.get("globalid"))
        source_id = properties.get("objectid")
        uid = f"bldg:{globalid or 'obj:' + str(source_id)}"
        address = join_parts(
            properties.get("prefix_addr"),
            properties.get("street_type_text"),
            properties.get("street_name"),
            properties.get("num_addr") or properties.get("addrnumbt"),
        )
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": feature["geometry"],
                "properties": common_properties(
                    uid=uid,
                    source="buildings",
                    source_id=source_id,
                    object_type="building",
                    name=clean_text(properties.get("ukrnamef")),
                    address=address,
                    district=clean_text(properties.get("district")),
                    lat=lat,
                    lon=lon,
                    attributes=properties,
                ),
            }
        )

    for feature in pick_evenly(shelter_features, TARGETS["shelters"]):
        properties = feature["properties"]
        centroid = geometry_centroid(feature.get("geometry"))
        if centroid is None:
            continue
        lat, lon = centroid
        source_id = properties.get("objectid")
        uid = f"shelter:{source_id}"
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": point_geometry(lon, lat),
                "properties": common_properties(
                    uid=uid,
                    source="shelters",
                    source_id=source_id,
                    object_type="shelter",
                    name=clean_text(properties.get("type")) or clean_text(properties.get("kind")),
                    address=clean_text(properties.get("address")),
                    district=clean_text(properties.get("district")),
                    lat=lat,
                    lon=lon,
                    attributes=properties,
                ),
            }
        )

    for stop in pick_evenly(stops, TARGETS["transport_stops"]):
        lat = float(stop["lat"])
        lon = float(stop["lon"])
        source_id = stop.get("uid")
        uid = f"stop:{source_id}"
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": point_geometry(lon, lat),
                "properties": common_properties(
                    uid=uid,
                    source="transport_stops",
                    source_id=source_id,
                    object_type="transport_stop",
                    name=clean_text(stop.get("label")),
                    address=clean_text(stop.get("addressThoroughfare")),
                    district=None,
                    lat=lat,
                    lon=lon,
                    attributes=stop,
                ),
            }
        )

    for playground in pick_evenly(playgrounds, TARGETS["playgrounds_sport"]):
        lat = float(playground["lat"])
        lon = float(playground["lng"])
        source_id = playground.get("id")
        uid = f"playground:{source_id}"
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": point_geometry(lon, lat),
                "properties": common_properties(
                    uid=uid,
                    source="playgrounds_sport",
                    source_id=source_id,
                    object_type="playground",
                    name=clean_text(playground.get("name")),
                    address=clean_text(playground.get("address")),
                    district=clean_text(playground.get("district")),
                    lat=lat,
                    lon=lon,
                    attributes=playground,
                ),
            }
        )

    for toilet in pick_evenly(toilets, TARGETS["public_toilets"]):
        lat = float(toilet["lat"])
        lon = float(toilet["lon"])
        source_id = toilet.get("uid")
        uid = f"toilet:{source_id}"
        address = join_parts(
            toilet.get("addressThoroughfare"),
            toilet.get("addressLocatorDesignator"),
            toilet.get("addressLocatorBuilding"),
        )
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": point_geometry(lon, lat),
                "properties": common_properties(
                    uid=uid,
                    source="public_toilets",
                    source_id=source_id,
                    object_type="public_toilet",
                    name=clean_text(toilet.get("organizationName")),
                    address=address,
                    district=None,
                    lat=lat,
                    lon=lon,
                    attributes=toilet,
                ),
            }
        )

    for container in pick_evenly(containers, TARGETS["waste_containers"]):
        lat = float(container["lat"])
        lon = float(container["lon"])
        source_id = container.get("uid")
        uid = f"container:{source_id}"
        waste_type = clean_text(container.get("wasteType"))
        address = join_parts(
            container.get("addressThoroughfare"),
            container.get("addressLocatorDesignator"),
            container.get("addressLocatorBuilding"),
        )
        features.append(
            {
                "type": "Feature",
                "id": uid,
                "geometry": point_geometry(lon, lat),
                "properties": common_properties(
                    uid=uid,
                    source="waste_containers",
                    source_id=source_id,
                    object_type="waste_container",
                    name=(
                        f"Контейнерний майданчик ({waste_type})"
                        if waste_type
                        else "Контейнерний майданчик"
                    ),
                    address=address,
                    district=None,
                    lat=lat,
                    lon=lon,
                    attributes=container,
                ),
            }
        )

    unified = {
        "type": "FeatureCollection",
        "schema_version": "1.0",
        "features": features,
    }
    output_path.write_text(
        json.dumps(unified, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    source_files = [
        sim_root / "buildings" / "buildings.geojson.gz",
        sim_root / "safety" / "shelters.geojson.gz",
        sim_root / "transport" / "stops.json.gz",
        sim_root / "amenities" / "playgrounds_sport.json",
        sim_root / "amenities" / "public_toilets.csv",
        sim_root / "amenities" / "waste_containers.csv.gz",
    ]
    actual_counts: dict[str, int] = {}
    for feature in features:
        source = feature["properties"]["source"]
        actual_counts[source] = actual_counts.get(source, 0) + 1

    meta = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "schema_version": "1.0",
        "description": (
            "Derived unified sample across buildings, shelters, transport stops, "
            "sport playgrounds, public toilets and waste containers. One common "
            "properties schema; the original record is kept under properties.attributes."
        ),
        "source_files": [
            {
                "file": str(path.relative_to(ROOT.parent.parent)).replace("\\", "/"),
                "sha256": sha256_file(path),
            }
            for path in source_files
        ],
        "target_counts": TARGETS,
        "actual_counts": actual_counts,
        "feature_count": len(features),
        "selection": (
            "Evenly spaced rows per source (160 buildings, 30 shelters, 30 stops, "
            "10 sport playgrounds, 10 public toilets, 10 waste containers)."
        ),
        "coordinate_reference": "EPSG:4326",
        "strict_bounds": {"lat": [LAT_MIN, LAT_MAX], "lon": [LON_MIN, LON_MAX]},
        "fixture_sha256": sha256_file(output_path),
        "fixture_bytes": output_path.stat().st_size,
    }
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"features={len(features)} counts={actual_counts} "
        f"sha256={meta['fixture_sha256']}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulation-root", type=Path, default=SIM_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--meta", type=Path, default=DEFAULT_META)
    args = parser.parse_args()
    build(args.simulation_root, args.output, args.meta)


if __name__ == "__main__":
    main()
