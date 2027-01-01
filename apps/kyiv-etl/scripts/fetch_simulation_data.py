#!/usr/bin/env python3
"""Download the raw multi-layer Kyiv simulation data pack.

Sources are listed in ``simulation_sources.json`` next to this script.
The script uses only the Python standard library.

ArcGIS layers are exported as GeoJSON in WGS84 (EPSG:4326) with six
decimal places of geometry precision (~0.1 m).  Static resources are saved
verbatim; large static files are gzip-compressed for the repository.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCES_PATH = ROOT / "scripts" / "simulation_sources.json"
OUT_ROOT = ROOT / "fixtures" / "simulation"
MANIFEST_PATH = OUT_ROOT / "manifest.json"
UNAVAILABLE_PATH = OUT_ROOT / "unavailable.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def http_get(url: str, timeout: int = 300, retries: int = 6) -> bytes:
    """GET *url* with retries and a browser-like User-Agent."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json,text/plain,*/*",
                },
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001 - network errors vary
            last_error = exc
            if attempt == retries:
                break
            delay = min(30, attempt * 3)
            print(
                f"    retry {attempt}/{retries - 1} in {delay}s: {exc}",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise RuntimeError(f"GET failed after {retries} attempts: {url}: {last_error}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def format_of(path: str) -> str:
    name = path.removesuffix(".gz")
    return Path(name).suffix.lower().lstrip(".")


def update_bbox(
    bbox: dict[str, float] | None,
    lon: float,
    lat: float,
) -> dict[str, float]:
    if bbox is None:
        return {"lon_min": lon, "lat_min": lat, "lon_max": lon, "lat_max": lat}
    bbox["lon_min"] = min(bbox["lon_min"], lon)
    bbox["lat_min"] = min(bbox["lat_min"], lat)
    bbox["lon_max"] = max(bbox["lon_max"], lon)
    bbox["lat_max"] = max(bbox["lat_max"], lat)
    return bbox


def iter_geometry_lonlat(coords: Any) -> Iterator[tuple[float, float]]:
    """Yield (lon, lat) pairs from GeoJSON geometry coordinates."""
    if not isinstance(coords, (list, tuple)):
        return
    if len(coords) >= 2 and all(isinstance(value, (int, float)) for value in coords[:2]):
        yield float(coords[0]), float(coords[1])
        return
    for item in coords:
        yield from iter_geometry_lonlat(item)


def iter_json_lonlat(node: Any) -> Iterator[tuple[float, float]]:
    """Find lat/lon pairs anywhere in a JSON record."""
    if isinstance(node, dict):
        lat = node.get("lat", node.get("latitude"))
        lon = node.get("lon", node.get("lng", node.get("longitude")))
        if lat is not None and lon is not None:
            try:
                yield float(lon), float(lat)
            except (TypeError, ValueError):
                pass
        for value in node.values():
            yield from iter_json_lonlat(value)
    elif isinstance(node, list):
        for value in node:
            yield from iter_json_lonlat(value)


def inspect_csv(data: bytes) -> dict[str, Any]:
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        return {
            "count": 0,
            "rows_with_coords": 0,
            "bbox": None,
            "coordinate_columns": None,
        }

    lower = [column.strip().lower() for column in header]

    def find_column(names: tuple[str, ...], suffix: str) -> int | None:
        for index, name in enumerate(lower):
            if name in names:
                return index
        for index, name in enumerate(lower):
            if name.endswith(suffix):
                return index
        return None

    lat_index = find_column(("lat", "latitude"), "lat")
    lon_index = find_column(("lon", "lng", "longitude"), "lon")
    count = 0
    rows_with_coords = 0
    bbox: dict[str, float] | None = None

    for row in reader:
        count += 1
        if lat_index is None or lon_index is None:
            continue
        if len(row) <= max(lat_index, lon_index):
            continue
        try:
            lat = float(row[lat_index])
            lon = float(row[lon_index])
        except (TypeError, ValueError):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        rows_with_coords += 1
        bbox = update_bbox(bbox, lon, lat)

    return {
        "count": count,
        "rows_with_coords": rows_with_coords,
        "bbox": bbox,
        "coordinate_columns": (
            [header[lat_index], header[lon_index]]
            if lat_index is not None and lon_index is not None
            else None
        ),
    }


def inspect_json(data: bytes) -> dict[str, Any]:
    payload = json.loads(data.decode("utf-8-sig"))
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        records = payload["data"]
    elif isinstance(payload, dict) and isinstance(payload.get("features"), list):
        records = payload["features"]
    else:
        records = []

    bbox: dict[str, float] | None = None
    records_with_coords = 0
    for record in records:
        found = False
        for lon, lat in iter_json_lonlat(record):
            bbox = update_bbox(bbox, lon, lat)
            found = True
        if found:
            records_with_coords += 1

    return {
        "count": len(records),
        "records_with_coords": records_with_coords,
        "bbox": bbox,
    }


def inspect_zip_entries(data: bytes) -> list[dict[str, Any]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return [
            {"name": info.filename, "size": info.file_size}
            for info in archive.infolist()
        ]


def static_inspection(data: bytes, path: str) -> dict[str, Any]:
    kind = format_of(path)
    if kind == "csv":
        return inspect_csv(data)
    if kind == "json":
        return inspect_json(data)
    if kind == "geojson":
        inspect = inspect_json(data)
        inspect["features_with_geometry"] = inspect.pop("records_with_coords", None)
        return inspect
    if kind == "zip":
        return {"count": None, "zip_entries": inspect_zip_entries(data)}
    return {"count": None}


def fetch_static(source: dict[str, Any], out_root: Path) -> dict[str, Any]:
    url = source["url"]
    data = http_get(url)
    compress = bool(source.get("compress", False))
    path = out_root / source["path"]
    path.parent.mkdir(parents=True, exist_ok=True)

    if compress:
        stored = gzip.compress(data, compresslevel=9, mtime=0)
        path.write_bytes(stored)
    else:
        stored = data
        path.write_bytes(stored)

    info = static_inspection(data, source["path"])
    info.update(
        {
            "compression": "gzip" if compress else "none",
            "uncompressed_bytes": len(data),
            "stored_bytes": len(stored),
            "sha256": hashlib.sha256(stored).hexdigest(),
            "resource_url": url,
        }
    )
    return info


def fetch_arcgis(
    source: dict[str, Any],
    out_root: Path,
    arcgis_base: str,
) -> dict[str, Any]:
    service = source["service"]
    layer = int(source["layer"])
    where = source.get("where", "1=1")
    out_fields = source.get("out_fields", "*")
    order_by = source.get("order_by", "objectid")
    page_size = int(source.get("page_size", 2000))
    precision = source.get("geometry_precision", 6)
    compress = bool(source.get("compress", True))

    quoted_service = "/".join(
        urllib.parse.quote(part, safe="") for part in service.split("/")
    )
    layer_url = f"{arcgis_base}/{quoted_service}/FeatureServer/{layer}"
    count_query = urllib.parse.urlencode(
        {"where": where, "returnCountOnly": "true", "f": "json"}
    )
    count_payload = json.loads(http_get(f"{layer_url}/query?{count_query}"))
    if "error" in count_payload:
        raise RuntimeError(f"ArcGIS count error: {count_payload['error']}")
    total = int(count_payload.get("count", 0))

    path = out_root / source["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    compressed = compress
    if compressed:
        output = gzip.GzipFile(
            filename=str(path),
            mode="wb",
            compresslevel=9,
            mtime=0,
        )
    else:
        output = path.open("wb")

    uncompressed_bytes = 0
    bbox: dict[str, float] | None = None
    features_with_geometry = 0
    fetched = 0
    offset = 0

    def write(data: bytes) -> None:
        nonlocal uncompressed_bytes
        output.write(data)
        uncompressed_bytes += len(data)

    try:
        write(b'{"type":"FeatureCollection","features":[')
        first = True
        while offset < total:
            page_query = urllib.parse.urlencode(
                {
                    "where": where,
                    "outFields": out_fields,
                    "returnGeometry": "true",
                    "outSR": "4326",
                    "f": "geojson",
                    "resultOffset": offset,
                    "resultRecordCount": page_size,
                    "orderByFields": order_by,
                    "geometryPrecision": precision,
                }
            )
            page_payload = json.loads(http_get(f"{layer_url}/query?{page_query}"))
            if "error" in page_payload:
                raise RuntimeError(f"ArcGIS query error: {page_payload['error']}")
            features = page_payload.get("features", [])
            if not features:
                break
            for feature in features:
                if not first:
                    write(b",")
                first = False
                write(
                    json.dumps(
                        feature,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                geometry = feature.get("geometry")
                if geometry:
                    features_with_geometry += 1
                    for lon, lat in iter_geometry_lonlat(geometry.get("coordinates")):
                        bbox = update_bbox(bbox, lon, lat)
                fetched += 1
            offset += len(features)
        write(b"]}")
    finally:
        output.close()

    return {
        "count": fetched,
        "count_from_service": total,
        "features_with_geometry": features_with_geometry,
        "bbox": bbox,
        "compression": "gzip" if compressed else "none",
        "uncompressed_bytes": uncompressed_bytes,
        "stored_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "resource_url": f"{layer_url}/query",
        "arcgis_layer_url": layer_url,
    }


def manifest_entry(
    source: dict[str, Any],
    info: dict[str, Any],
    fetched_at: str,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": source["id"],
        "group": source["group"],
        "path": source["path"],
        "kind": source["kind"],
        "format": format_of(source["path"]),
        "compression": info.get("compression"),
        "count": info.get("count"),
        "expected_count": source.get("expected_count"),
        "stored_bytes": info.get("stored_bytes"),
        "uncompressed_bytes": info.get("uncompressed_bytes"),
        "sha256": info.get("sha256"),
        "bbox": info.get("bbox"),
        "dataset_title": source.get("dataset_title"),
        "dataset_urls": source.get("dataset_urls", []),
        "resource_url": info.get("resource_url"),
        "note": source.get("note"),
        "license": (
            "CC BY 4.0"
            if source.get("dataset_urls")
            else "Kyiv City open GIS (no separate data.gov.ua license link found)"
        ),
        "fetched_at": fetched_at,
    }
    for key in (
        "rows_with_coords",
        "records_with_coords",
        "features_with_geometry",
        "coordinate_columns",
        "zip_entries",
        "count_from_service",
        "arcgis_layer_url",
    ):
        if key in info:
            entry[key] = info[key]
    if source["kind"] == "arcgis":
        entry["service"] = source["service"]
        entry["layer"] = source["layer"]
        entry["where"] = source.get("where", "1=1")
    return entry


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"sources": []}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        help="Comma-separated source ids to refresh.",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip sources whose files already exist and are in manifest.json.",
    )
    args = parser.parse_args()

    config = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    sources = config["sources"]
    arcgis_base = config["arcgis_base"]
    by_id = {source["id"]: source for source in sources}

    selected = sources
    if args.only:
        wanted = [item.strip() for item in args.only.split(",") if item.strip()]
        unknown = [item for item in wanted if item not in by_id]
        if unknown:
            print(f"Unknown source ids: {', '.join(unknown)}", file=sys.stderr)
            return 2
        selected = [by_id[item] for item in wanted]

    existing = load_manifest()
    entries = {entry["id"]: entry for entry in existing.get("sources", [])}
    errors: dict[str, str] = {
        error["id"]: error["error"] for error in existing.get("errors", [])
    }
    fetched_at = datetime.now().astimezone().isoformat(timespec="seconds")

    for index, source in enumerate(selected, start=1):
        source_id = source["id"]
        destination = OUT_ROOT / source["path"]
        if args.skip_existing and destination.exists() and source_id in entries:
            print(f"[{index}/{len(selected)}] {source_id}: skipped (exists)")
            continue
        print(
            f"[{index}/{len(selected)}] {source_id}: "
            f"{source['kind']} -> {source['path']}"
        )
        try:
            if source["kind"] == "static":
                info = fetch_static(source, OUT_ROOT)
            elif source["kind"] == "arcgis":
                info = fetch_arcgis(source, OUT_ROOT, arcgis_base)
            else:
                raise ValueError(f"Unknown source kind: {source['kind']}")
            entries[source_id] = manifest_entry(source, info, fetched_at)
            errors.pop(source_id, None)
            print(
                f"    count={info.get('count')} "
                f"stored={info.get('stored_bytes')} bytes "
                f"bbox={info.get('bbox')}"
            )
        except Exception as exc:  # noqa: BLE001 - report and continue
            errors[source_id] = str(exc)
            print(f"    ERROR: {exc}", file=sys.stderr)

    ordered_sources = [
        entries[source["id"]] for source in sources if source["id"] in entries
    ]
    manifest = {
        "generated_at": fetched_at,
        "download_date": datetime.now().astimezone().strftime("%Y-%m-%d"),
        "timezone": "Europe/Kyiv",
        "note": (
            "ArcGIS layers are exported in WGS84 (EPSG:4326) with "
            "geometryPrecision=6 (~0.1 m). Static files are stored as "
            "downloaded, except for gzip compression where marked."
        ),
        "sources": ordered_sources,
        "unavailable": config.get("unavailable", []),
        "errors": [
            {"id": source_id, "error": error}
            for source_id, error in sorted(errors.items())
        ],
    }
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    UNAVAILABLE_PATH.write_text(
        json.dumps(config.get("unavailable", []), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )

    total_stored = sum(entry.get("stored_bytes") or 0 for entry in ordered_sources)
    print(
        f"\nDone: {len(ordered_sources)} sources, "
        f"{total_stored / (1024 * 1024):.1f} MiB stored, "
        f"{len(errors)} error(s)."
    )
    if errors:
        for source_id, error in sorted(errors.items()):
            print(f"  {source_id}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
