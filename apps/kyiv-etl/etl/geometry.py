"""GeoJSON geometry helpers: representative point for a feature."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any


def iter_lonlat(coordinates: Any) -> Iterator[tuple[float, float]]:
    """Yield every (lon, lat) pair from a GeoJSON coordinates tree."""
    if not isinstance(coordinates, (list, tuple)):
        return
    if len(coordinates) >= 2 and all(
        isinstance(value, (int, float)) for value in coordinates[:2]
    ):
        yield float(coordinates[0]), float(coordinates[1])
        return
    for item in coordinates:
        yield from iter_lonlat(item)


def ring_centroid(ring: list[list[float]]) -> tuple[float, float, float]:
    """Return (signed area, center_x, center_y) of a linear ring."""
    if not ring or len(ring) < 3:
        return 0.0, 0.0, 0.0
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


def _average(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    if not points:
        return None
    return (
        sum(point[1] for point in points) / len(points),
        sum(point[0] for point in points) / len(points),
    )


def geometry_centroid(geometry: dict[str, Any] | None) -> tuple[float, float] | None:
    """Return a representative (lat, lon) for a GeoJSON geometry.

    Polygons use an area-weighted centroid (holes are subtracted); points and
    lines use the average of their vertices.  ``None`` means the geometry is
    absent or has no usable coordinates.
    """
    if not isinstance(geometry, dict):
        return None
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    try:
        if geometry_type == "Point":
            return float(coordinates[1]), float(coordinates[0])
        if geometry_type == "MultiPoint":
            return _average([(float(x), float(y)) for x, y in coordinates])
        if geometry_type == "LineString":
            return _average([(float(x), float(y)) for x, y in coordinates])
        if geometry_type == "MultiLineString":
            points = [
                (float(x), float(y)) for line in coordinates for x, y in line
            ]
            return _average(points)
        if geometry_type == "Polygon":
            return _polygon_centroid(coordinates)
        if geometry_type == "MultiPolygon":
            total_area = 0.0
            sum_x = 0.0
            sum_y = 0.0
            for polygon in coordinates:
                centroid = _polygon_centroid(polygon)
                if centroid is None:
                    continue
                area = _polygon_net_area(polygon)
                total_area += area
                sum_x += centroid[1] * area
                sum_y += centroid[0] * area
            if total_area == 0:
                return None
            return sum_y / total_area, sum_x / total_area
    except (TypeError, ValueError, IndexError):
        return None
    return None


def _polygon_net_area(rings: list[list[list[float]]]) -> float:
    if not rings:
        return 0.0
    area = abs(ring_centroid(rings[0])[0])
    for hole in rings[1:]:
        area -= abs(ring_centroid(hole)[0])
    return max(area, 0.0)


def _polygon_centroid(
    rings: list[list[list[float]]],
) -> tuple[float, float] | None:
    if not rings:
        return None
    area, center_x, center_y = ring_centroid(rings[0])
    total_area = abs(area)
    sum_x = center_x * total_area
    sum_y = center_y * total_area
    for hole in rings[1:]:
        hole_area, hole_x, hole_y = ring_centroid(hole)
        hole_area = abs(hole_area)
        if hole_area >= total_area:
            continue
        total_area -= hole_area
        sum_x -= hole_x * hole_area
        sum_y -= hole_y * hole_area
    if total_area == 0:
        return None
    return sum_y / total_area, sum_x / total_area
