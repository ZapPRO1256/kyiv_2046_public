#!/usr/bin/env python3
"""Render fixtures/simulation/README.md from manifest.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM_ROOT = ROOT / "fixtures" / "simulation"
MANIFEST = SIM_ROOT / "manifest.json"
README = SIM_ROOT / "README.md"

GROUP_ORDER = [
    ("base", "Базові шари", "Адміністративні райони та вуличний каркас."),
    (
        "buildings",
        "Будівлі та адреси",
        "Полігони будівель, адресні точки, комунальна власність і адресний реєстр.",
    ),
    (
        "transport",
        "Транспорт і паркування",
        "GTFS-розклад, зупинки, метро, фунікулер, електричка, трамвай, паркування.",
    ),
    (
        "safety",
        "Безпека",
        "Укриття та пункти незламності.",
    ),
    (
        "amenities",
        "Благоустрій та інфраструктура",
        "Бювети, зелені зони, майданчики, вбиральні, відходи, тварини, кладовища.",
    ),
    (
        "culture",
        "Культура",
        "Заклади культури та пам'ятки.",
    ),
    (
        "education",
        "Освіта",
        "Дитячі садки, школи, спортивні школи, заклади профосвіти.",
    ),
    (
        "trade",
        "Торгівля",
        "Тимчасові споруди та об'єкти торгівлі.",
    ),
]


def human_bytes(value: int | None) -> str:
    if value is None:
        return "—"
    size = float(value)
    for unit in ("Б", "КіБ", "МіБ", "ГіБ"):
        if size < 1024 or unit == "ГіБ":
            return f"{size:.1f} {unit}" if unit != "Б" else f"{int(size)} Б"
        size /= 1024
    return f"{value} Б"


def escape_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def count_cell(entry: dict) -> str:
    count = entry.get("count")
    if count is not None:
        return str(count).replace(",", " ")
    zip_entries = entry.get("zip_entries")
    if zip_entries:
        return f"{len(zip_entries)} файлів"
    return "—"


def source_cell(entry: dict) -> str:
    title = entry.get("dataset_title") or "Kyiv City GIS"
    urls = entry.get("dataset_urls") or []
    if not urls:
        return escape_cell(title)
    suffix = f" (+{len(urls) - 1})" if len(urls) > 1 else ""
    return f"[{escape_cell(title)}]({urls[0]}){suffix}"


def render() -> str:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sources = manifest["sources"]
    by_group: dict[str, list[dict]] = {}
    for entry in sources:
        by_group.setdefault(entry["group"], []).append(entry)

    total_stored = sum(entry.get("stored_bytes") or 0 for entry in sources)
    total_uncompressed = sum(entry.get("uncompressed_bytes") or 0 for entry in sources)
    unavailable = manifest.get("unavailable", [])
    errors = manifest.get("errors", [])

    lines: list[str] = []
    lines.append("# Kyiv simulation data pack")
    lines.append("")
    lines.append(
        "Багатошаровий знімок відкритих даних Києва для майбутніх симуляцій "
        "інфраструктури. Це **додатковий** пакет до обов'язкової фікстури "
        "[`../sample_raw.json`](../sample_raw.json) (250 укриттів для ETL/QA); "
        "сам `sample_raw.json` не змінювався."
    )
    lines.append("")
    lines.append(
        f"- Зібрано: **{manifest.get('download_date')}** "
        f"(`{manifest.get('generated_at')}`)."
    )
    lines.append(f"- Джерел: **{len(sources)}**; недоступних шарів: **{len(unavailable)}**.")
    lines.append(
        f"- Розмір на диску: **{human_bytes(total_stored)}** "
        f"(без стиснення: {human_bytes(total_uncompressed)})."
    )
    lines.append(
        "- Повний машинночитний опис із SHA-256, межами координат і посиланнями: "
        "[`manifest.json`](manifest.json)."
    )
    lines.append("")
    lines.append("## Як читати")
    lines.append("")
    lines.append(
        "Файли з суфіксом `.gz` — це gzip; решта — звичайні CSV/JSON/GeoJSON/XLSX/ZIP. "
        "ArcGIS-шари експортовані в WGS84 (EPSG:4326) з `geometryPrecision=6` (~0,1 м). "
        "Статичні файли збережені як завантажені; великі — у gzip. "
        "Приклад:"
    )
    lines.append("")
    lines.append("```python")
    lines.append("import gzip, json")
    lines.append("")
    lines.append(
        'with gzip.open("fixtures/simulation/buildings/address_points.geojson.gz", '
        '"rt", encoding="utf-8") as fh:'
    )
    lines.append("    collection = json.load(fh)")
    lines.append('print(len(collection["features"]))')
    lines.append("```")
    lines.append("")
    lines.append("## Каталог")
    lines.append("")

    for group, title, description in GROUP_ORDER:
        entries = by_group.get(group, [])
        if not entries:
            continue
        lines.append(f"### {title} (`{group}/`)")
        lines.append("")
        lines.append(description)
        lines.append("")
        lines.append("| Файл | Записів | Розмір | Джерело | Примітка |")
        lines.append("| --- | ---: | ---: | --- | --- |")
        for entry in entries:
            path = entry["path"]
            lines.append(
                "| [{path}]({path}) | {count} | {size} | {source} | {note} |".format(
                    path=path,
                    count=count_cell(entry),
                    size=human_bytes(entry.get("stored_bytes")),
                    source=source_cell(entry),
                    note=escape_cell(entry.get("note") or ""),
                )
            )
        lines.append("")

    lines.append("## Відомі особливості та аномалії")
    lines.append("")
    lines.append(
        "- **Шари без координат:** `trade/temporary_structures.csv.gz` (3 048 рядків), "
        "`trade/temporary_structures_participation.csv.gz` (1 982), "
        "`amenities/green_removal_acts.csv.gz` (43 287) і `amenities/waste_landfills.csv` "
        "(3) мають колонки lat/lon, але вони порожні у 100% рядків. Для торгівлі "
        "координати є в `trade/trade_objects_*.geojson.gz` (1 247 точок); решту "
        "потрібно геокодувати за адресою."
    )
    lines.append(
        "- **`amenities/playgrounds_all.csv.gz`:** координати заповнені лише у 979 із "
        "2 997 рядків; 2 016 порожні, 2 нечислові, 5 поза межами Києва (наприклад, "
        "lat=lon=50.49954; 49.36/23.53). Для картування краще "
        "`amenities/playgrounds_sport.json` (1 164 записи, усі з координатами)."
    )
    lines.append(
        "- **`amenities/waste_containers.csv.gz`:** 6 746 із 6 796 рядків мають "
        "координати; 49 порожні, 1 поза межами Києва."
    )
    lines.append(
        "- **`culture/cultural_institutions.csv`:** 286 записів, 1 точка поза межами "
        "Києва (lon 30.8815)."
    )
    lines.append(
        "- **Межі ETL `lat 50.2–50.6`, `lon 30.2–30.8`** — це евристика, а не межа "
        "міста. У повних шарах за неї виходять 2 із 11 районів, 5 із 211 403 будівель "
        "і 3 із 3 239 зупинок GIS (max lat 50.6205). У `culture/landmarks.geojson.gz` "
        "1 об'єкт із 1 233 має `geometry: null`. Для симуляційного пакета ці записи "
        "збережені; ETL-валідація має або приймати їх, або свідомо відкидати."
    )
    lines.append(
        "- **`amenities/green_removal_acts.csv.gz`:** 43 287 рядків, але без "
        "координат — це журнал видалення зелених насаджень, а не просторовий шар."
    )
    lines.append("")

    if unavailable:
        lines.append("## Недоступні шари")
        lines.append("")
        lines.append(
            "Станом на дату збору ці API не віддали дані: хост "
            "`gisserver.kyivcity.gov.ua` не резолвиться (NXDOMAIN), а відповідних "
            "сервісів немає на production-хості `gis.kyivcity.gov.ua`. "
            "Посилання на набори збережено для повторної спроби."
        )
        lines.append("")
        lines.append("| Набір | Причина |")
        lines.append("| --- | --- |")
        for item in unavailable:
            title = item.get("dataset_title") or item.get("id")
            url = item.get("dataset_url")
            title_cell = (
                f"[{escape_cell(title)}]({url})" if url else escape_cell(title)
            )
            lines.append(
                f"| {title_cell} | {escape_cell(item.get('reason', ''))} |"
            )
        lines.append("")

    if errors:
        lines.append("## Помилки останнього запуску")
        lines.append("")
        lines.append("| ID | Помилка |")
        lines.append("| --- | --- |")
        for error in errors:
            lines.append(
                f"| `{escape_cell(error.get('id'))}` | "
                f"{escape_cell(error.get('error'))} |"
            )
        lines.append("")

    lines.append("## Як перезавантажити")
    lines.append("")
    lines.append("З каталогу `apps/kyiv-etl`:")
    lines.append("")
    lines.append("```powershell")
    lines.append("python scripts/fetch_simulation_data.py")
    lines.append("```")
    lines.append("")
    lines.append(
        "Окремий шар: `python scripts/fetch_simulation_data.py --only buildings`. "
        "Скрипт перезаписує вибрані файли та оновлює `manifest.json`. "
        "Повторний запуск на тих самих даних має давати ті самі SHA-256 "
        "(для gzip використовується `mtime=0`)."
    )
    lines.append("")
    lines.append("## Ліцензія")
    lines.append("")
    lines.append(
        "Набори з `data.gov.ua` — Creative Commons Attribution (CC BY 4.0), "
        "якщо на сторінці набору не зазначено інше. Шари без окремої сторінки "
        "на `data.gov.ua` взяті з офіційного міського GIS і позначені в "
        "`manifest.json`. При публікації результатів посилайтеся на "
        "розпорядників даних (КМДА / Київська міська рада)."
    )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    README.write_text(render(), encoding="utf-8")


if __name__ == "__main__":
    main()
