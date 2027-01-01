# Kyiv ETL — будівлі Києва + simulation pack

> **Статус:** виконано пункти 1–3 завдання: реальний датасет, ETL-скрипт,
> офлайн-тести й QA-аудит. Додатково зібрано багатошаровий пакет для симуляцій.
> Скринкаст і PR-опис залишаються ручними кроками поза репозиторієм.

## 1. Джерело даних

Основна фікстура — **будівлі Києва**, а не укриття. Джерело:

| Параметр | Значення |
| --- | --- |
| Назва набору | **Адресний реєстр** (КМДА) |
| Сторінка набору на data.gov.ua | <https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3> |
| Шар | `KYIV_API/Адреси_полі`, `FeatureServer/0` «Будівлі» |
| Формат | GeoJSON (`FeatureCollection`, полігони) |
| **Дата завантаження повного шару** | **2026-12-29** (знімок simulation pack) |
| Дата формування фікстури | 2027-01-01 |
| Ліцензія | Creative Commons Attribution (CC BY 4.0) |
| Обсяг повного шару | 211 403 об'єкти; 26 199 679 байт `.gz` (230 567 603 байти після розпакування) |
| SHA-256 повного `.gz` | `2233d6dc392105252eb1b3354bbe687eff32ee600f010db0253c2bdbd1627514` |
| Bbox повного шару | `lat 50.225826–50.585752`, `lon 30.241355–30.812621` |

Шар будівель — частина офіційного міського GIS, пов'язаного з набором
«Адресний реєстр». Повний знімок завантажується скриптом
[`scripts/fetch_simulation_data.py`](scripts/fetch_simulation_data.py) і лежить у
[`fixtures/simulation/buildings/buildings.geojson.gz`](fixtures/simulation/buildings/buildings.geojson.gz).
ArcGIS-експорт використовує WGS84 (EPSG:4326) і `geometryPrecision=6` (~0,1 м).

## 2. Фікстура `fixtures/sample_raw.json`

| Параметр | Значення |
| --- | --- |
| Файл | [`fixtures/sample_raw.json`](fixtures/sample_raw.json) |
| Формат | GeoJSON `FeatureCollection` |
| Кількість рядків | **250 об'єктів (`features`)** |
| SHA-256 фікстури | `e647938e4014d09754399a87d45b254141f99ed547ec2c1d39accf059cf210fc` |
| Розмір | 552 495 байт |
| Метадані вибірки | [`fixtures/sample_raw.meta.json`](fixtures/sample_raw.meta.json) |

**Як сформовано:** детермінована вибірка з повного шару. До неї включено всі
5 будинків із центроїдом поза межами ETL, усі 28 значень `floors`, які не є
цілим числом, усі 3 рядки з дубльованим `buildcode` і 1 рядок із порожнім
`buildcode`. Решта 213 рядків рівномірно розподілені по шару. Значення
`properties` і `geometry` не редагувалися; змінено лише склад масиву та
форматування JSON. Фікстура успадковує `geometryPrecision=6` від експорту.

### Що вже видно у зрізі

| Рядок | objectid | Аномалія | Обробка ETL |
| ---: | ---: | --- | --- |
| 48–52 | 39739–39743 | Центроїд поза `lon ≤ 30.8` (30.8119–30.8126) | Відхилено, `rejected.json` |
| 246–248 | 210903–210905 | Один `buildcode = b0212062`, різні `globalid`, `addrcode`, геометрія | Усі 3 прийнято; зафіксовано `business_key_collision` |
| 249 | 210982 | `buildcode = null`, `globalid` є | Прийнято; ключ за `globalid` |
| 10 | 8653 | `floors = "1-2-4"` | Прийнято; `floors = 4.0`, `floors_raw = "1-2-4"` |
| 236 | 210642 | `floors = "підвал"` | Прийнято; `floors = null`, `floors_raw = "підвал"` |
| 24 | 15956 | Порожні `ukrnamef`, `addrcode`, `floors` | Прийнято; поля `null` |
| 1 | 1 | `district = null` (у шарі порожній для всіх) | Прийнято; `district = null` |

Повний розбір — у [`TEST_REPORT.md`](TEST_REPORT.md).

## 3. ETL

### Запуск

З каталогу `apps/kyiv-etl`:

```powershell
python -m pip install -r requirements.txt
python -m etl.run --input fixtures/sample_raw.json --db data/kyiv.db --output-dir reports
```

Очікуваний перший запуск:

```text
total=250 inserted=245 updated=0 unchanged=0 rejected=5 conflicts=0 duplicates=0 business_key_collisions=1
```

Повторний запуск на тих самих даних:

```text
total=250 inserted=0 updated=0 unchanged=245 rejected=5 conflicts=0 duplicates=0 business_key_collisions=1
```

`data/kyiv.db` створюється автоматично і не комітиться. `reports/` містить
`rejected.json`, `conflicts.json`, `summary.json`. За замовчуванням
`--output-dir` — поточна директорія.

### Що робить пайплайн

- **Pydantic v2** (`etl/models.py`): обов'язкові `objectid`, геометрія (для
  полігонів), обчислені/передані `lat`/`lon`, нормалізація рядків, `globalid`,
  `floors`, адреси.
- **Координати:** для полігонів береться центроїд (площинний, з відніманням
  отворів); для точок — сама точка. Перевірка: `lat ∈ [50.2, 50.6]`,
  `lon ∈ [30.2, 30.8]`.
- **Стабільний ключ** (`etl/keys.py`): `bldg:gid:<globalid>` — `globalid`
  унікальний у шарі. `objectid` — локальний і може змінюватися при
  перепублікації, а `buildcode`/`addrcode` не гарантовано унікальні
  (`buildcode` відсутній в 1 рядку і дубльований у 3; `addrcode` спільний для
  багатьох будинків). Якщо `globalid` немає/некоректний, використовується
  детермінований хеш нормалізованих `buildcode`, `addrcode`, адреси, назви,
  центроїда й типу геометрії: `bldg:h:<32 hex>`.
- **Конфлікти в одному файлі:** явна політика **last-wins** за стабільним
  ключем. Кожна відмінна версія потрапляє в `conflicts.json` із номерами
  рядків, полем-переможцем і списком змінених полів. Ідентичні дублікати
  згортаються й рахуються окремо (`duplicates`). Дублікати `buildcode` не
  вважаються конфліктом стабільного ключа: усі будинки зберігаються, а
  колізія бізнес-коду пишеться як `business_key_collision`.
- **Ідемпотентний UPSERT** у SQLite (`etl/db.py`): порівняння `content_hash`
  (SHA-256 канонічного JSON нормалізованого запису, `attributes` і геометрії).
  Однаковий хеш → `unchanged`, інший → `updated`, новий ключ → `inserted`.
  Унікальний `PRIMARY KEY` гарантує відсутність дублів.
- **Помилки файлу:** порожній, битий JSON/CSV або файл без записів → код
  виходу 2, запис рівня файлу в `rejected.json`, БД не змінюється.
- **Звіти:** `rejected.json` — список `{row, objectid, globalid, errors}`;
  `conflicts.json` — список конфліктів/колізій; `summary.json` — лічильники.

### Тести та лінти

```powershell
python -m pytest
python -m ruff check .
```

11 тестів (реальна фікстура з двома прогонами, відбраковка, оновлення,
конфлікт одного ключа, бізнес-колізія, fallback-ключ, CSV, битий JSON,
порожній файл, битий CSV, CLI-зведення) проходять повністю офлайн.

## 4. Розширений пакет для симуляцій

Окремо від `sample_raw` зібрано 56 шарів у [`fixtures/simulation/`](fixtures/simulation/)
(39,6 МіБ на диску): будівлі, адресні точки, комунальна власність, GTFS,
зупинки, метро/фунікулер/електричка, паркування, укриття, пункти незламності,
благоустрій, культура, освіта, торгівля. Каталог — у
[`fixtures/simulation/README.md`](fixtures/simulation/README.md), машинні
метадані — у [`manifest.json`](fixtures/simulation/manifest.json).

Частина шарів недоступна (пляжі, велосипедна мережа, психологічна допомога,
перекриття доріг, доступність будівель): хост `gisserver.kyivcity.gov.ua` не
резолвиться (NXDOMAIN), а на production-хості цих сервісів немає. Перелік — у
[`unavailable.json`](fixtures/simulation/unavailable.json).

### Уніфікований зріз для майбутніх симуляцій

[`fixtures/unified_sample.json`](fixtures/unified_sample.json) — похідний
GeoJSON на 250 об'єктів із єдиною схемою: 160 будинків, 30 укриттів, 30 зупинок,
10 спортивних майданчиків, 10 вбиралень, 10 контейнерних майданчиків. Опис
полів, `uid`, `coord_status` і `attributes` — у
[`fixtures/UNIFIED_SCHEMA.md`](fixtures/UNIFIED_SCHEMA.md). Це допоміжний
артефакт, а не вхід ETL; сира фікстура залишається `sample_raw.json`.

## 5. Відтворення даних

```powershell
python scripts/fetch_simulation_data.py   # повні шари, у т.ч. buildings
python scripts/build_building_fixture.py  # sample_raw.json + meta
python scripts/build_unified_sample.py    # unified_sample.json + meta
```

`fetch_simulation_data.py` використовує лише стандартну бібліотеку, робить
retry і пише SHA-256/bbox у `manifest.json`. Повний шар будівель має
211 403 об'єкти; під час повторного завантаження кількість і хеш можуть
змінитися, бо набір оновлюється щодня.

## 6. Що залишилося поза репозиторієм

- 2–3-хвилинний скринкаст запуску ETL, аналізу аномалій і `pytest`.
- PR із посиланням на Issue та скринкаст.
- За потреби — окрема нормалізація багатошарового пакета для конкретної моделі
  симуляції.
