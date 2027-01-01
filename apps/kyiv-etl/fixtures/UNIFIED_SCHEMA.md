# Уніфікований зріз `fixtures/unified_sample.json`

Це **похідний** (derived) демонстраційний зріз для майбутніх симуляцій, а не
обов'язкова сира фікстура. Сира фікстура для ETL — [`sample_raw.json`](sample_raw.json)
(250 будинків із незміненими значеннями).

## Склад

| Джерело (`source`) | `object_type` | Кількість |
| --- | --- | ---: |
| `buildings` | `building` | 160 |
| `shelters` | `shelter` | 30 |
| `transport_stops` | `transport_stop` | 30 |
| `playgrounds_sport` | `playground` | 10 |
| `public_toilets` | `public_toilet` | 10 |
| `waste_containers` | `waste_container` | 10 |
| **Разом** | | **250** |

Рядки в кожному джерелі вибрані рівномірно по всьому шару, детерміновано.
Метадані, SHA-256 джерел і вибірки — у
[`unified_sample.meta.json`](unified_sample.meta.json).

## Схема

Файл — GeoJSON `FeatureCollection` з `schema_version: "1.0"`. Кожен об'єкт має
`id` (дорівнює `properties.uid`), `geometry` та однаковий набір `properties`:

| Поле | Тип | Опис |
| --- | --- | --- |
| `uid` | string | Стабільний ID з префіксом джерела: `bldg:<globalid>`, `shelter:<objectid>`, `stop:<uid>`, `playground:<id>`, `toilet:<uid>`, `container:<uid>` |
| `source` | string | Назва джерела з таблиці вище |
| `source_id` | string / int | ID у вихідному шарі |
| `object_type` | string | Уніфікований тип об'єкта |
| `name` | string / null | Назва або короткий опис |
| `address` | string / null | Адреса; для будинків складена з `prefix_addr`, `street_type_text`, `street_name`, `num_addr` |
| `district` | string / null | Район, якщо він є в джерелі |
| `lat`, `lon` | number | WGS84; для полігонів — центроїд, для точкових шарів — координати точки |
| `coord_status` | string | `ok` або `outside_strict_bounds` відносно `lat 50.2–50.6`, `lon 30.2–30.8` |
| `attributes` | object | Повний вихідний запис (properties / JSON-об'єкт / CSV-рядок) без геометрії |

## Геометрія

- `buildings` — вихідний полігон `Polygon`/`MultiPolygon` (WGS84, `geometryPrecision=6`).
- `shelters`, `transport_stops`, `playgrounds_sport`, `public_toilets`,
  `waste_containers` — `Point` з `lat`/`lon`.

## Обмеження

- Це вибірка, а не повний набір. Повні шари лежать у `fixtures/simulation/`.
- У шарі будинків поле `district` порожнє для всіх записів; для будинків
  `district = null`.
- Частина джерел не має району або повної адреси; відповідні поля — `null`.
- `coord_status` не відкидає об'єкти: він лише позначає вихід за формальні межі ETL.

## Відтворення

З `apps/kyiv-etl`:

```powershell
python scripts/build_unified_sample.py
```

Скрипт читає `fixtures/simulation/` і перезаписує `unified_sample.json` та
`unified_sample.meta.json`.
