"""Offline ETL tests: real fixture, rejection, idempotency and conflicts."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from etl.pipeline import run_pipeline
from etl.run import main

GUID_1 = "11111111-1111-4111-8111-111111111111"
GUID_2 = "22222222-2222-4222-8222-222222222222"
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sample_raw.json"


def make_feature(
    *,
    objectid: int = 1,
    globalid: str | None = GUID_1,
    name: str = "Тестовий будинок",
    lon: float = 30.5,
    lat: float = 50.45,
    **properties: object,
) -> dict:
    props: dict[str, object] = {
        "objectid": objectid,
        "globalid": globalid,
        "buildcode": f"b{objectid}",
        "ukrnamef": name,
        "Shape__Area": 100.0,
    }
    props.update(properties)
    return {
        "type": "Feature",
        "properties": props,
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
    }


def write_collection(path: Path, features: list[dict]) -> None:
    path.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def run_case(tmp_path: Path, input_file: Path) -> tuple:
    return run_pipeline(
        input_file,
        tmp_path / "kyiv.db",
        tmp_path / "reports",
    )


def db_count(db_path: Path, where: str = "", params: tuple = ()) -> int:
    conn = sqlite3.connect(db_path)
    try:
        sql = "SELECT COUNT(*) FROM buildings"
        if where:
            sql += f" WHERE {where}"
        return conn.execute(sql, params).fetchone()[0]
    finally:
        conn.close()


def test_real_fixture_loads_and_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "kyiv.db"
    reports = tmp_path / "reports"

    first = run_pipeline(FIXTURE, db, reports)
    assert first.exit_code == 0
    assert first.summary["total"] == 250
    assert first.summary["inserted"] == 245
    assert first.summary["updated"] == 0
    assert first.summary["unchanged"] == 0
    assert first.summary["rejected"] == 5
    assert first.summary["conflicts"] == 0
    assert first.summary["duplicates"] == 0
    assert first.summary["business_key_collisions"] == 1
    assert first.summary["input_format"] == "geojson"
    assert [entry["row"] for entry in first.rejected] == [48, 49, 50, 51, 52]
    assert db_count(db) == 245
    assert (reports / "rejected.json").is_file()
    assert (reports / "conflicts.json").is_file()
    assert (reports / "summary.json").is_file()

    second = run_pipeline(FIXTURE, db, reports)
    assert second.exit_code == 0
    assert second.summary["inserted"] == 0
    assert second.summary["updated"] == 0
    assert second.summary["unchanged"] == 245
    assert second.summary["rejected"] == 5
    assert db_count(db) == 245


def test_rejects_bad_coordinates_and_missing_fields(tmp_path: Path) -> None:
    input_file = tmp_path / "input.geojson"
    valid = make_feature(objectid=1, globalid=GUID_1)
    bad_lon = make_feature(objectid=2, globalid=GUID_2, lon=30.9)
    missing_id = make_feature(objectid=3, globalid=GUID_2)
    del missing_id["properties"]["objectid"]
    write_collection(input_file, [valid, bad_lon, missing_id])

    result = run_case(tmp_path, input_file)
    assert result.exit_code == 0
    assert result.summary["total"] == 3
    assert result.summary["inserted"] == 1
    assert result.summary["rejected"] == 2
    assert [entry["row"] for entry in result.rejected] == [2, 3]
    assert result.rejected[0]["errors"][0]["loc"] == "lon"
    assert "lon must be within" in result.rejected[0]["errors"][0]["msg"]
    assert result.rejected[1]["errors"][0]["loc"] == "objectid"
    rejected = json.loads((tmp_path / "reports" / "rejected.json").read_text())
    assert len(rejected) == 2
    assert all({"row", "errors", "objectid", "globalid"} <= set(item) for item in rejected)
    assert db_count(tmp_path / "kyiv.db") == 1


def test_update_existing_record(tmp_path: Path) -> None:
    input_file = tmp_path / "input.geojson"
    db = tmp_path / "kyiv.db"
    reports = tmp_path / "reports"
    write_collection(input_file, [make_feature(objectid=1, name="Стара назва")])
    first = run_pipeline(input_file, db, reports)
    assert first.summary["inserted"] == 1

    write_collection(input_file, [make_feature(objectid=1, name="Нова назва")])
    second = run_pipeline(input_file, db, reports)
    assert second.summary["inserted"] == 0
    assert second.summary["updated"] == 1
    assert second.summary["unchanged"] == 0
    conn = sqlite3.connect(db)
    try:
        name = conn.execute("SELECT name FROM buildings").fetchone()[0]
    finally:
        conn.close()
    assert name == "Нова назва"
    assert db_count(db) == 1


def test_same_stable_key_conflict_last_wins(tmp_path: Path) -> None:
    input_file = tmp_path / "input.geojson"
    write_collection(
        input_file,
        [
            make_feature(objectid=1, globalid=GUID_1, name="Перша"),
            make_feature(objectid=2, globalid=GUID_1, name="Друга"),
        ],
    )
    result = run_case(tmp_path, input_file)
    assert result.summary["inserted"] == 1
    assert result.summary["conflicts"] == 1
    assert result.summary["duplicates"] == 0
    stable_conflicts = [
        entry for entry in result.conflicts if entry["type"] == "stable_key"
    ]
    assert len(stable_conflicts) == 1
    assert stable_conflicts[0]["winner_row"] == 2
    assert "name" in stable_conflicts[0]["changed_fields"]
    conn = sqlite3.connect(tmp_path / "kyiv.db")
    try:
        name = conn.execute("SELECT name FROM buildings").fetchone()[0]
    finally:
        conn.close()
    assert name == "Друга"
    assert db_count(tmp_path / "kyiv.db") == 1


def test_business_key_collision_is_logged_without_losing_rows(tmp_path: Path) -> None:
    input_file = tmp_path / "input.geojson"
    write_collection(
        input_file,
        [
            make_feature(objectid=1, globalid=GUID_1, buildcode="shared"),
            make_feature(objectid=2, globalid=GUID_2, buildcode="shared"),
        ],
    )
    result = run_case(tmp_path, input_file)
    assert result.summary["inserted"] == 2
    assert result.summary["conflicts"] == 0
    assert result.summary["business_key_collisions"] == 1
    collisions = [
        entry
        for entry in result.conflicts
        if entry["type"] == "business_key_collision"
    ]
    assert len(collisions) == 1
    assert collisions[0]["value"] == "shared"
    assert collisions[0]["rows"] == [1, 2]
    assert db_count(tmp_path / "kyiv.db") == 2


def test_fallback_key_when_globalid_is_missing(tmp_path: Path) -> None:
    input_file = tmp_path / "input.geojson"
    write_collection(
        input_file,
        [make_feature(objectid=1, globalid=None, name="Без GUID")],
    )
    result = run_case(tmp_path, input_file)
    assert result.summary["inserted"] == 1
    conn = sqlite3.connect(tmp_path / "kyiv.db")
    try:
        key = conn.execute("SELECT key FROM buildings").fetchone()[0]
    finally:
        conn.close()
    assert key.startswith("bldg:h:")


def test_csv_input_and_floor_normalisation(tmp_path: Path) -> None:
    input_file = tmp_path / "input.csv"
    input_file.write_text(
        "objectid,globalid,ukrnamef,floors,lat,lon\n"
        f"1,{GUID_1},Тест,1-2-4,50.45,30.5\n",
        encoding="utf-8",
    )
    result = run_case(tmp_path, input_file)
    assert result.summary["input_format"] == "csv"
    assert result.summary["inserted"] == 1
    conn = sqlite3.connect(tmp_path / "kyiv.db")
    try:
        floors, floors_raw = conn.execute(
            "SELECT floors, floors_raw FROM buildings"
        ).fetchone()
    finally:
        conn.close()
    assert floors == 4
    assert floors_raw == "1-2-4"


def test_broken_json_is_a_clean_error_and_does_not_touch_db(tmp_path: Path) -> None:
    input_file = tmp_path / "broken.json"
    input_file.write_text("{ not valid json", encoding="utf-8")
    result = run_pipeline(
        input_file,
        tmp_path / "kyiv.db",
        tmp_path / "reports",
    )
    assert result.exit_code == 2
    assert result.summary["error"]
    assert result.summary["total"] == 0
    assert not (tmp_path / "kyiv.db").exists()
    rejected = json.loads((tmp_path / "reports" / "rejected.json").read_text())
    assert rejected[0]["row"] is None
    assert rejected[0]["errors"][0]["type"] == "input_format"


def test_empty_file_and_empty_csv_are_clean_errors(tmp_path: Path) -> None:
    for name, content in (("empty.json", ""), ("empty.csv", "")):
        input_file = tmp_path / name
        input_file.write_text(content, encoding="utf-8")
        result = run_pipeline(
            input_file,
            tmp_path / f"{name}.db",
            tmp_path / f"reports-{name}",
        )
        assert result.exit_code == 2
        assert result.summary["error"]
        assert not (tmp_path / f"{name}.db").exists()


def test_broken_csv_is_a_clean_error(tmp_path: Path) -> None:
    input_file = tmp_path / "broken.csv"
    input_file.write_text(
        'objectid,globalid,ukrnamef\n1,"unclosed quote,50.4,30.5\n',
        encoding="utf-8",
    )
    result = run_pipeline(
        input_file,
        tmp_path / "kyiv.db",
        tmp_path / "reports",
    )
    assert result.exit_code == 2
    assert "CSV" in result.summary["error"]
    assert not (tmp_path / "kyiv.db").exists()


def test_cli_prints_required_summary_fields(
    tmp_path: Path, capsys
) -> None:
    input_file = tmp_path / "input.geojson"
    write_collection(input_file, [make_feature(objectid=1)])
    code = main(
        [
            "--input",
            str(input_file),
            "--db",
            str(tmp_path / "kyiv.db"),
            "--output-dir",
            str(tmp_path / "reports"),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    for key in (
        "total=",
        "inserted=",
        "updated=",
        "unchanged=",
        "rejected=",
        "conflicts=",
    ):
        assert key in captured.out
