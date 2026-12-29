# Kyiv ETL — реальні дані Києва (укриття + simulation pack)

> **Статус:** виконано пункт 1 завдання — завантаження реального відкритого датасета та збереження його срізу.
> Додатково зібрано розширений багатошаровий пакет даних для майбутніх симуляцій у `fixtures/simulation/`.
> ETL-скрипт, тести та QA-аудит (`TEST_REPORT.md`) ще не додані — це наступні етапи.

## 1. Джерело даних

| Параметр | Значення |
| --- | --- |
| Назва набору | **Дані про розташування захисних споруд цивільного захисту** |
| Розпорядник | Київська міська державна адміністрація (КМДА) |
| Сторінка набору на data.gov.ua | <https://data.gov.ua/dataset/16026e7a-65dc-48cb-98ec-51fd702b8ef8> |
| Ресурс | `shelters` — GeoJSON (JSON із координатами) |
| Сторінка ресурсу | <https://data.gov.ua/dataset/16026e7a-65dc-48cb-98ec-51fd702b8ef8/resource/02ae92b7-f75a-4c87-9801-702df71adfc5> |
| Кінцева точка завантаження | `https://gis.kyivcity.gov.ua/server/rest/services/KYIV_API/stiykist/MapServer/0/query?...&f=geojson` (повний URL — у розділі «Відтворення») |
| **Дата завантаження** | **2026-12-29, 17:49 (Europe/Kyiv, UTC+02:00)** |
| Ліцензія | Creative Commons Attribution (CC BY 4.0) |
| Останнє оновлення на порталі (на момент завантаження) | 2026-12-24 11:08 |
| Частота оновлення | Частіше ніж раз на добу |
| Обсяг повного набору на момент завантаження | 4 779 об'єктів (`features`), 4 423 983 байти |
| SHA-256 повного файлу | `ff4ee307804697f2cf6be7b05881bb974005509b8da4d85644e53ad26d287bea` |

Джерело — офіційний портал відкритих даних України `data.gov.ua`, а не стороннє дзеркало.
Дані завантажено через кінцеву точку API, опубліковану в ресурсі `shelters` цього набору.

## 2. Фікстура `fixtures/sample_raw.json`

| Параметр | Значення |
| --- | --- |
| Файл | [`fixtures/sample_raw.json`](fixtures/sample_raw.json) |
| Формат | GeoJSON `FeatureCollection` (JSON) |
| Кількість рядків | **250 об'єктів (`features`)** |
| Зріз повного набору | об'єкти **1900–2149** включно (1-based, суцільний діапазон) |
| Відповідність номерів | рядок 1 фікстури = об'єкт 1900 джерела; рядок 250 = об'єкт 2149 джерела |
| SHA-256 фікстури | `6eb684aa7ac19f2b0db02caeffa51e97086a40f656ed4d5873f213ebb067b427` |
| Розмір | 299 553 байти |

**Що саме змінено:** лише (1) масив `features` скорочено до суцільного зрізу з 250 об'єктів
та (2) JSON відформатовано з відступом для читабельності (джерело віддається одним рядком).
Значення, ключі, вкладеність `geometry`/`properties` і порядок полів у кожному об'єкті
збережено без змін. Кожен об'єкт фікстури перевірено порівнянням із відповідним об'єктом
повного файлу (`==` після розбору JSON). Через переформатування SHA-256 фікстури
відрізняється від SHA-256 повного файлу — це очікувано.

### Чому саме такий зріз

Повний набір оновлюється частіше ніж раз на добу, тому для відтворюваних тестів потрібен
зафіксований знімок. Вибрано суцільний діапазон 1900–2149, бо він містить реальні аномалії,
потрібні для подальшого QA-аудиту (порожні координати, `null` у критичних полях, рядкові
«sentinel»-значення `"<Null>"`, дублікати адрес/координат), і при цьому не вимагає жодної
правки даних. Рядки не «чистилися» і не перекладалися.

### Що вже видно у зрізі (для наступного QA-аудиту)

| Рядок фікстури | Об'єкт джерела | Аномалія / фрагмент |
| --- | --- | --- |
| 1 | 1900 | `type: null`, `actual: null`, `working_time: null`, `type_ownership: null`, `owner: null`; при цьому `address` присутня |
| 69 | 1968 | `address: null`; `type: "Вхід в станцію метро"`; `owner`, `tel`, `type_ownership`, `invalid` — `null` |
| 94 | 1993 | `owner: "<Null>"`, `tel: "<Null>"`, `type_ownership: "<Null>"` — рядкові заглушки замість порожніх значень |
| 120 | 2019 | `address: null`; `objectid: 107528` |
| 210 | 2109 | `lat: null`, `long: null` у `properties`, хоча `geometry.coordinates` містить `[30.445468765000044, 50.372001467000075]`; `actual: null` |
| 50 і 212 | 1949 і 2111 | повний дубль бізнес-полів (однакова адреса `вул. Борщагівська, 144`, однакові координати `50.446703, 30.450896`), але різні `objectid` (`107458` / `107619`) |
| 54 і 244 | 1953 і 2143 | повний дубль бізнес-полів (адреса `б-р Чоколівський — вул. Ушинського`, координати `50.437375, 30.452881`), різні `objectid` (`107462` / `107651`) |

Додатково: у срезі 249 об'єктів із заповненими `lat`/`long` (діапазон
`lat 50.34602–50.53693`, `long 30.279028–30.701586`), 1 — із порожніми; значення `type`
не нормалізовані (`"Найпростіше укриття"` — 193, `"Найпростіші укриття"` — 9, `"Укриття"` — 6,
`null` — 1). Це справжні особливості джерела, а не результат редагування.

## 2.1. Розширений пакет даних для симуляцій (`fixtures/simulation/`)

Окремо від обов'язкової фікстури `sample_raw.json` зібрано багатошаровий пакет
`fixtures/simulation/` — щоб потім відновлювати інфраструктуру Києва в симуляціях.
Обов'язкова фікстура з 250 укриттів при цьому **не змінювалася**.

Пакет охоплює:

- **будівлі:** 211 403 полігони будівель і споруд, 46 740 адресних точок,
  17 303 об'єкти комунальної власності, 47 329 записів адресного реєстру;
- **транспорт:** GTFS Static (розклад, маршрути, зупинки, форми, trips),
  зупинки, метро, фунікулер, Київська кільцева електричка, швидкісний трамвай,
  паркувальні майданчики/місця/зони, пункти продажу транспортних карток;
- **безпека:** 4 779 укриттів, 1 338 пунктів незламності;
- **інфраструктура/благоустрій:** бювети, зелені зони, акти видалення зелених
  насаджень, дитячі/спортивні майданчики, громадські вбиральні, контейнери,
  полігони, зони вигулу тварин, кладовища;
- **культура й освіта:** заклади культури, пам'ятки, дитячі садки (2026),
  школи (2019), спортивні школи, заклади профосвіти;
- **торгівля:** тимчасові споруди (CSV без координат) та об'єкти торгівлі
  з координатами (GeoJSON, 1 247 точок).

Не всі шари мають заповнені координати: частина CSV містить колонки `lat`/`lon`,
але вони порожні. Перелік таких шарів, відсоток заповненості та аномалії
(зокрема вихід окремих об'єктів за формальні межі ETL) описані в розділі
«Відомі особливості та аномалії» у [`fixtures/simulation/README.md`](fixtures/simulation/README.md).

Джерела й кількості описані у [`fixtures/simulation/README.md`](fixtures/simulation/README.md)
та машинночитному [`fixtures/simulation/manifest.json`](fixtures/simulation/manifest.json).
Основні джерела — сторінки `data.gov.ua`; окремі шари взяті з офіційного міського
GIS і позначені в маніфесті як такі, що не мають окремої сторінки на `data.gov.ua`.
Дата збору пакета — **2026-12-29 (Europe/Kyiv)**.

Частина шарів недоступна станом на дату збору: пляжі, велосипедна мережа, пункти
психологічної допомоги, перекриття доріг, доступність будівель. Причина — хост
`gisserver.kyivcity.gov.ua` не резолвиться (NXDOMAIN), а відповідні сервіси відсутні
на production-хості `gis.kyivcity.gov.ua`. Перелік із посиланнями на набори даних —
у [`fixtures/simulation/unavailable.json`](fixtures/simulation/unavailable.json).

ArcGIS-шари експортовані в WGS84 (EPSG:4326) з `geometryPrecision=6` (~0,1 м);
статичні файли збережені як завантажені, великі — у `.gz`. Приклад читання:

```python
import gzip, json

with gzip.open("fixtures/simulation/buildings/address_points.geojson.gz", "rt", encoding="utf-8") as f:
    collection = json.load(f)
```

Повне завантаження пакета (потрібен інтернет; ідемпотентно перезаписує файли):

```powershell
python scripts/fetch_simulation_data.py
```

## 3. Відтворення завантаження

Повний URL ресурсу (той самий, що на сторінці data.gov.ua):

```text
https://gis.kyivcity.gov.ua/server/rest/services/KYIV_API/stiykist/MapServer/0/query?where=1%3D1&text=&objectIds=&time=&timeRelation=esriTimeRelationOverlaps&geometry=&geometryType=esriGeometryEnvelope&inSR=&spatialRel=esriSpatialRelIntersects&distance=&units=esriSRUnit_Meter&relationParam=&outFields=*&returnGeometry=true&returnTrueCurves=false&maxAllowableOffset=&geometryPrecision=&outSR=&havingClause=&returnIdsOnly=false&returnCountOnly=false&orderByFields=&groupByFieldsForStatistics=&outStatistics=&returnZ=false&returnM=false&gdbVersion=&historicMoment=&returnDistinctValues=false&resultOffset=&resultRecordCount=&resultType=none&returnExtentOnly=false&sqlFormat=none&datumTransformation=&parameterValues=&rangeValues=&quantizationParameters=&uniqueIds=&returnUniqueIdsOnly=false&featureEncoding=esriDefault&f=geojson
```

Приклад завантаження та отримання срізу (PowerShell + Python):

```powershell
Invoke-WebRequest -Uri '<повний URL вище>' -OutFile shelters_full.geojson
```

```python
import json

with open("shelters_full.geojson", encoding="utf-8") as f:
    data = json.load(f)

slice_ = {"type": data["type"], "features": data["features"][1899:2149]}
with open("apps/kyiv-etl/fixtures/sample_raw.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(slice_, f, ensure_ascii=False, indent=2)
    f.write("\n")
```

Повний файл на момент завантаження мав 4 779 об'єктів і SHA-256
`ff4ee307804697f2cf6be7b05881bb974005509b8da4d85644e53ad26d287bea`. Оскільки набір
оновлюється щодня, під час повторного завантаження кількість об'єктів і хеш можуть
відрізнятися.

## 4. Наступні кроки (ще не реалізовано)

- ETL-скрипт `etl/` з валідацією через Pydantic v2, детермінованим ключем, обробкою
  конфліктів/дублікатів та ідемпотентним UPSERT у SQLite.
- `TEST_REPORT.md` з розбором аномалій саме з цієї фікстури.
- Офлайн-тести `pytest` і перевірка `ruff check`.
- За потреби — окрема нормалізація багатошарового пакета `fixtures/simulation/`
  (будівлі, транспорт, інфраструктура) для симуляцій.
