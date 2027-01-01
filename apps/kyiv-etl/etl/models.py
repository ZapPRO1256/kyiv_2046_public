"""Pydantic v2 model for a Kyiv building record."""

from __future__ import annotations

from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from etl.geometry import geometry_centroid
from etl.utils import (
    clean_text,
    is_empty,
    join_parts,
    normalize_guid,
    parse_floors,
)

LAT_MIN, LAT_MAX = 50.2, 50.6
LON_MIN, LON_MAX = 30.2, 30.8

SUPPORTED_GEOMETRY_TYPES = {
    "Point",
    "MultiPoint",
    "LineString",
    "MultiLineString",
    "Polygon",
    "MultiPolygon",
}


class BuildingRecord(BaseModel):
    """Normalised building record.

    The raw GeoJSON feature properties are preserved in ``attributes``.  The
    explicit ``lat``/``lon`` fields are the representative point used for the
    Kyiv bounds check (polygon centroid for buildings, point for point layers).
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    objectid: int
    globalid: str | None = None
    buildcode: str | None = None
    addrcode: str | None = None

    name: str | None = Field(default=None, alias="ukrnamef")
    name_short: str | None = Field(default=None, alias="ukrnames")
    address: str | None = None
    district: str | None = None

    floors: float | None = None
    floors_raw: str | None = None
    area: float | None = Field(default=None, alias="Shape__Area")

    group_name: str | None = Field(default=None, alias="groupname")
    class_name: str | None = Field(default=None, alias="classname")
    building_class: int | None = Field(default=None, alias="buildclass")
    condition: int | None = Field(default=None, alias="buildst")
    material: int | None = Field(default=None, alias="buildmater")
    fire_resistance: int | None = Field(default=None, alias="buildfire")
    characteristic: str | None = Field(default=None, alias="buildchar")

    street_name: str | None = None
    street_type: str | None = Field(default=None, alias="street_type_text")
    num_addr: str | None = None
    prefix_addr: str | None = None
    addrnumbt: str | None = None
    nametopo: str | None = None

    lat: float
    lon: float
    geometry: dict[str, Any] | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    object_type: str = "building"

    @model_validator(mode="before")
    @classmethod
    def _prepare_input(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        raw = dict(data)
        if isinstance(raw.get("properties"), dict):
            properties = dict(raw["properties"])
            geometry = raw.get("geometry")
            raw = properties
            if geometry is not None:
                raw["geometry"] = geometry

        attributes = {
            key: value
            for key, value in raw.items()
            if key not in {"geometry", "attributes"}
        }
        raw["attributes"] = attributes

        geometry = raw.get("geometry")
        if geometry is not None and (
            is_empty(raw.get("lat")) or is_empty(raw.get("lon"))
        ):
            centroid = geometry_centroid(geometry)
            if centroid is not None:
                raw["lat"], raw["lon"] = centroid

        if is_empty(raw.get("address")):
            raw["address"] = join_parts(
                raw.get("prefix_addr"),
                raw.get("street_type_text"),
                raw.get("street_name"),
                raw.get("num_addr") or raw.get("addrnumbt"),
            )

        if "floors" in raw:
            floors_value = raw.get("floors")
            raw["floors_raw"] = None if is_empty(floors_value) else str(floors_value)
            raw["floors"] = parse_floors(floors_value)
        elif "floors_raw" in raw:
            raw["floors"] = parse_floors(raw.get("floors_raw"))

        return raw

    @field_validator("globalid", mode="before")
    @classmethod
    def _clean_globalid(cls, value: Any) -> str | None:
        return normalize_guid(value)

    @field_validator(
        "buildcode",
        "addrcode",
        "name",
        "name_short",
        "address",
        "district",
        "group_name",
        "class_name",
        "characteristic",
        "street_name",
        "street_type",
        "num_addr",
        "prefix_addr",
        "addrnumbt",
        "nametopo",
        mode="before",
    )
    @classmethod
    def _clean_strings(cls, value: Any) -> str | None:
        return clean_text(value)

    @field_validator("area", mode="before")
    @classmethod
    def _clean_area(cls, value: Any) -> Any:
        return None if is_empty(value) else value

    @field_validator(
        "building_class",
        "condition",
        "material",
        "fire_resistance",
        mode="before",
    )
    @classmethod
    def _clean_int_fields(cls, value: Any) -> Any:
        return None if is_empty(value) else value

    @field_validator("lat")
    @classmethod
    def _validate_lat(cls, value: float) -> float:
        if not LAT_MIN <= value <= LAT_MAX:
            raise ValueError(
                f"lat must be within [{LAT_MIN}, {LAT_MAX}], got {value}"
            )
        return value

    @field_validator("lon")
    @classmethod
    def _validate_lon(cls, value: float) -> float:
        if not LON_MIN <= value <= LON_MAX:
            raise ValueError(
                f"lon must be within [{LON_MIN}, {LON_MAX}], got {value}"
            )
        return value

    @field_validator("geometry")
    @classmethod
    def _validate_geometry(
        cls, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        if value is None:
            return None
        if not isinstance(value, dict):
            # Pydantic converts ValueError into a validation error; TypeError
            # would escape the validator, so keep ValueError here.
            raise ValueError("geometry must be a GeoJSON object or null")  # noqa: TRY004
        if value.get("type") not in SUPPORTED_GEOMETRY_TYPES:
            raise ValueError(f"unsupported geometry type: {value.get('type')!r}")
        if "coordinates" not in value or value.get("coordinates") is None:
            raise ValueError("geometry.coordinates is required")
        if geometry_centroid(value) is None:
            raise ValueError("geometry has no usable coordinates")
        return value
