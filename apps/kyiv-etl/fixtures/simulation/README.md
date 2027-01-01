# Kyiv simulation data pack

Багатошаровий знімок відкритих даних Києва для майбутніх симуляцій інфраструктури. Це **додатковий** пакет до обов'язкової фікстури [`../sample_raw.json`](../sample_raw.json) (250 будинків для ETL/QA); пакет не є входом ETL.

- Зібрано: **2026-12-29** (`2026-12-29T19:00:04+02:00`).
- Джерел: **56**; недоступних шарів: **6**.
- Розмір на диску: **39.6 МіБ** (без стиснення: 355.4 МіБ).
- Повний машинночитний опис із SHA-256, межами координат і посиланнями: [`manifest.json`](manifest.json).

## Як читати

Файли з суфіксом `.gz` — це gzip; решта — звичайні CSV/JSON/GeoJSON/XLSX/ZIP. ArcGIS-шари експортовані в WGS84 (EPSG:4326) з `geometryPrecision=6` (~0,1 м). Статичні файли збережені як завантажені; великі — у gzip. Приклад:

```python
import gzip, json

with gzip.open("fixtures/simulation/buildings/address_points.geojson.gz", "rt", encoding="utf-8") as fh:
    collection = json.load(fh)
print(len(collection["features"]))
```

## Каталог

### Базові шари (`base/`)

Адміністративні райони та вуличний каркас.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [base/districts.geojson.gz](base/districts.geojson.gz) | 11 | 47.4 КіБ | [Адресний реєстр](https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3) | Шар 'Райони' сервісу Адреси_полі — 11 адміністративних районів Києва. |
| [base/streets.geojson.gz](base/streets.geojson.gz) | 2896 | 493.0 КіБ | [Адресний реєстр](https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3) | Шар 'Вулиці' сервісу Адреси — осьовий каркас вулиць Києва. Поле Shape__Length виключено: запит із ним повертає ArcGIS 400. |

### Будівлі та адреси (`buildings/`)

Полігони будівель, адресні точки, комунальна власність і адресний реєстр.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [buildings/address_points.geojson.gz](buildings/address_points.geojson.gz) | 46740 | 6.0 МіБ | [Адресний реєстр](https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3) | Шар 'Повна адреса (геокодер)' — адресні точки з addrcode/buildcode, повною адресою та районом. |
| [buildings/buildings.geojson.gz](buildings/buildings.geojson.gz) | 211403 | 25.0 МіБ | [Адресний реєстр](https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3) | Шар 'Будівлі' — 211 403 полігони будівель і споруд з типом, поверховістю, матеріалом, станом, адресою; поле district у цьому експорті порожнє для всіх записів. З цього шару сформовано fixtures/sample_raw.json (250 будинків). |
| [buildings/communal_property.csv.gz](buildings/communal_property.csv.gz) | 17303 | 985.1 КіБ | [Перелік об’єктів комунальної власності](https://data.gov.ua/dataset/cd8b20a0-cd11-41f0-b80c-9645f5f9cc67) | 17 303 об'єкти комунальної власності: власник, балансоутримувач, площа, призначення, стан. Без координат — прив'язується через адресу/ідентифікатор. |
| [buildings/communal_property_schema.csv](buildings/communal_property_schema.csv) | 35 | 12.5 КіБ | [Перелік об’єктів комунальної власності](https://data.gov.ua/dataset/cd8b20a0-cd11-41f0-b80c-9645f5f9cc67) | Схема/словник полів для buildings.csv. |
| [buildings/address_registry.csv.gz](buildings/address_registry.csv.gz) | 47329 | 486.9 КіБ | [Адресний реєстр](https://data.gov.ua/dataset/f158362b-afad-40eb-b8f3-3f28e4296bb3) | 47 329 записів адресного реєстру (рішення, статус, кадастровий номер). Без координат; геометрія — в address_points/buildings. |

### Транспорт і паркування (`transport/`)

GTFS-розклад, зупинки, метро, фунікулер, електричка, трамвай, паркування.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [transport/stops.json.gz](transport/stops.json.gz) | 2990 | 124.1 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Статичний JSON зупинок (2 990 записів) з uid, code, label, description, lat, lon та адресними полями. |
| [transport/stops_gis.geojson.gz](transport/stops_gis.geojson.gz) | 3239 | 278.8 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Актуальний точковий шар зупинок із сервісу transport_public (3 239 точок). |
| [transport/gtfs_static.zip](transport/gtfs_static.zip) | 9 файлів | 1.3 МіБ | [Розклад руху міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/ffcfe39a-1c8f-4cc2-8c5e-fc977fe5faf9) | GTFS Static ZIP (1.3 МБ): agency, routes, stop_times, stops, trips, shapes, calendar, calendar_dates, feed_info. |
| [transport/routes.csv](transport/routes.csv) | 96 | 24.4 КіБ | [Розклад руху міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/ffcfe39a-1c8f-4cc2-8c5e-fc977fe5faf9) | Довідник маршрутів (uid, agencyId, shortName, fullName, type, colour). |
| [transport/agency.csv](transport/agency.csv) | 13 | 2.6 КіБ | [Розклад руху міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/ffcfe39a-1c8f-4cc2-8c5e-fc977fe5faf9) | Довідник перевізників (Київпастранс, метрополітен, фунікулер, метро тощо). |
| [transport/metro_exits.geojson.gz](transport/metro_exits.geojson.gz) | 260 | 24.0 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Виходи станцій метрополітену (260 точок). |
| [transport/metro_stations.geojson.gz](transport/metro_stations.geojson.gz) | 52 | 5.4 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Станції метрополітену, точкові (52). |
| [transport/metro_lines.geojson.gz](transport/metro_lines.geojson.gz) | 98 | 23.4 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Лінії метрополітену (98 сегментів). |
| [transport/metro_vestibules.geojson.gz](transport/metro_vestibules.geojson.gz) | 76 | 14.3 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Вестибюлі станцій метрополітену (76 полігонів). |
| [transport/metro_station_polygons.geojson.gz](transport/metro_station_polygons.geojson.gz) | 52 | 22.3 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Станції метрополітену, полігональні (52). |
| [transport/funicular_stations.geojson.gz](transport/funicular_stations.geojson.gz) | 2 | 476 Б | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Станції Київського фунікулеру (2 точки). |
| [transport/funicular_line.geojson.gz](transport/funicular_line.geojson.gz) | 2 | 727 Б | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Лінія Київського фунікулеру (2 сегменти). |
| [transport/city_express_platforms.geojson.gz](transport/city_express_platforms.geojson.gz) | 34 | 3.0 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Платформи Київської кільцевої електрички (34 точки). |
| [transport/city_express_line.geojson.gz](transport/city_express_line.geojson.gz) | 80 | 29.6 КіБ | [Дані про місце розміщення зупинок міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/5070cf9f-2934-49d0-be37-ec82dfa8425d) | Лінія Київської кільцевої електрички (80 сегментів). |
| [transport/fast_tram_lines.geojson.gz](transport/fast_tram_lines.geojson.gz) | 18 | 5.5 КіБ | [Розклад руху міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/ffcfe39a-1c8f-4cc2-8c5e-fc977fe5faf9) | Лінії швидкісного трамваю (18). |
| [transport/fast_tram_stops.geojson.gz](transport/fast_tram_stops.geojson.gz) | 47 | 3.8 КіБ | [Розклад руху міського електричного та автомобільного транспорту](https://data.gov.ua/dataset/ffcfe39a-1c8f-4cc2-8c5e-fc977fe5faf9) | Зупинки/станції швидкісного трамваю (47 полігонів). |
| [transport/ptks_locations.geojson.gz](transport/ptks_locations.geojson.gz) | 163 | 10.7 КіБ | Kyiv City GIS — Transport/PTKS_v4_locations | Пункти продажу/поповнення транспортних карток (ПТКС), 163 локації. Окремого набору на data.gov.ua не знайдено; шар із транспортного сервісу міста. |
| [transport/parking_lots.geojson.gz](transport/parking_lots.geojson.gz) | 1191 | 253.3 КіБ | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Паркувальні майданчики (1 191 полігон). |
| [transport/parking_spaces.geojson.gz](transport/parking_spaces.geojson.gz) | 115 | 11.8 КіБ | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Паркувальні місця (115 полігонів) — додатковий шар Parking-сервісу. |
| [transport/parking_zone_1.geojson.gz](transport/parking_zone_1.geojson.gz) | 11 | 14.2 КіБ | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Паркувальна зона 1 (2026), 11 полігонів. |
| [transport/parking_zone_2.geojson.gz](transport/parking_zone_2.geojson.gz) | 34 | 56.5 КіБ | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Паркувальна зона 2 (2026), 34 полігони. |
| [transport/parking_zone_3.geojson.gz](transport/parking_zone_3.geojson.gz) | 3 | 76.2 КіБ | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Паркувальна зона 3 (2026), 3 полігони. |
| [transport/parking_operators.csv](transport/parking_operators.csv) | 1 | 582 Б | [Дані про паркування, зокрема розміщення майданчиків, їх операторів, обладнання та функціонування](https://data.gov.ua/dataset/124386d7-c33b-476c-b99c-c7c1d503d7e5) | Довідник операторів паркування (невеликий CSV). |
| [transport/bicycle_network_schema.csv](transport/bicycle_network_schema.csv) | 22 | 4.1 КіБ | [Велосипедна мережа Києва](https://data.gov.ua/dataset/d2e37023-5012-4b7c-a401-22f761340d4e) | Тільки схема полів: сам шар bicycleNetwork недоступний (див. unavailable.json). |

### Безпека (`safety/`)

Укриття та пункти незламності.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [safety/shelters.geojson.gz](safety/shelters.geojson.gz) | 4779 | 656.0 КіБ | [Дані про розташування захисних споруд цивільного захисту](https://data.gov.ua/dataset/16026e7a-65dc-48cb-98ec-51fd702b8ef8) | Повний шар укриттів (4 779). |
| [safety/points_of_invincibility.geojson.gz](safety/points_of_invincibility.geojson.gz) | 1338 | 126.1 КіБ | [Дані про розташування пунктів обігріву (пунктів незламності) в місті Києві](https://data.gov.ua/dataset/d6750947-9a0a-4ad5-9f6a-0f5ba2c2a637) | Пункти обігріву / пункти незламності (1 338 точок). |

### Благоустрій та інфраструктура (`amenities/`)

Бювети, зелені зони, майданчики, вбиральні, відходи, тварини, кладовища.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [amenities/buvettes.geojson.gz](amenities/buvettes.geojson.gz) | 181 | 19.8 КіБ | [Бюветні комплекси, розташовані на території міста Києва](https://data.gov.ua/dataset/aa653434-69d3-43a3-b609-5a580d48df16) | Бюветні комплекси (181 точка). |
| [amenities/green_zones.geojson.gz](amenities/green_zones.geojson.gz) | 1085 | 472.8 КіБ | Kyiv City GIS — Zelenbud/RZZK | Зелені зони, парки, сквери, бульвари Києва (1 085 полігонів; шари 7–11 сервісу містять однаковий набір). Окремого набору на data.gov.ua не знайдено. |
| [amenities/green_removal_acts.csv.gz](amenities/green_removal_acts.csv.gz) | 43287 | 946.7 КіБ | [Дані про зелені насадження, що підлягають видаленню, відповідно до виданих актів обстеження зелених насаджень](https://data.gov.ua/dataset/9542f0ad-ccf0-43d8-b616-2de4efbc0e08) | 43 287 рядків: вид, порода, стан, висота, діаметр. Колонки lat/lon присутні, але порожні у 100% рядків — геоприв'язки немає, потрібне геокодування за адресою. |
| [amenities/playgrounds_sport.json](amenities/playgrounds_sport.json) | 1164 | 691.4 КіБ | [Дані про дитячі, спортивні та інші майданчики для дозвілля та відпочинку, що перебувають у комунальній власності](https://data.gov.ua/dataset/d2387032-3158-4257-876b-71ec5cc446d7) | Спортивні майданчики (1 164 записи з lat/lng; усі в межах Києва). |
| [amenities/playgrounds_all.csv.gz](amenities/playgrounds_all.csv.gz) | 2997 | 113.9 КіБ | [Дані про дитячі, спортивні та інші майданчики для дозвілля та відпочинку, що перебувають у комунальній власності](https://data.gov.ua/dataset/d2387032-3158-4257-876b-71ec5cc446d7) | Усі майданчики: 2 997 рядків, але lat/lon заповнені лише у 979; є аномальні значення (lat=lon=50.49954; 49.36/23.53). |
| [amenities/public_toilets.csv](amenities/public_toilets.csv) | 38 | 24.6 КіБ | [Дані про розміщення громадських вбиралень комунальної власності](https://data.gov.ua/dataset/f37bb647-f3dd-4144-8a57-9674984bf950) | Громадські вбиральні (38 записів з lat/lon). |
| [amenities/waste_containers.csv.gz](amenities/waste_containers.csv.gz) | 6796 | 183.9 КіБ | [Дані про місцезнаходження комунальних контейнерів (за категоріями), контейнерних майданчиків, місць прийому небезпечних відходів, вторинної сировини](https://data.gov.ua/dataset/9dcb49e2-9ae6-42cc-9949-cc841592431d) | Контейнери/майданчики: 6 796 рядків, з них 6 746 з lat/lon; 49 порожні, 1 поза межами Києва. |
| [amenities/waste_landfills.csv](amenities/waste_landfills.csv) | 3 | 2.9 КіБ | [Дані про місцезнаходження комунальних об’єктів управління відходами, їх площі та обсяги надходжень](https://data.gov.ua/dataset/e7e3aab3-5b07-4e07-8a25-afd02931b9f9) | 3 записи; колонки landfillLat/landfillLon присутні, але порожні у 100% рядків — координат немає. |
| [amenities/dog_playgrounds.csv](amenities/dog_playgrounds.csv) | 58 | 27.5 КіБ | [Дані про місцезнаходження зон для вигулу домашніх тварин](https://data.gov.ua/dataset/d2eadf8e-d017-4961-82cf-2fe5f9328744) | Зони вигулу тварин (58 записів з lat/lon). |
| [amenities/dog_infrastructure.csv](amenities/dog_infrastructure.csv) | 109 | 47.4 КіБ | [Дані про місцезнаходження зон для вигулу домашніх тварин](https://data.gov.ua/dataset/d2eadf8e-d017-4961-82cf-2fe5f9328744) | Інфраструктура для тварин (109 записів з lat/lon). |
| [amenities/cemeteries.csv](amenities/cemeteries.csv) | 30 | 19.1 КіБ | [Реєстр кладовищ у місті Києві](https://data.gov.ua/dataset/29e55189-ddbe-4fad-8888-10af7a02d5b1) | Кладовища (30 записів), без координат — лише адреси й контакти. |
| [amenities/beaches_schema.csv](amenities/beaches_schema.csv) | 50 | 7.8 КіБ | [Перелік муніципальних пляжів Києва](https://data.gov.ua/dataset/01913668-a2ff-408a-ac62-e1293251a14d) | Тільки схема полів: сам шар municipalBeaches недоступний (див. unavailable.json). |

### Культура (`culture/`)

Заклади культури та пам'ятки.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [culture/cultural_institutions.csv](culture/cultural_institutions.csv) | 286 | 207.8 КіБ | [Перелік закладів культури та закладів освіти сфери культури](https://data.gov.ua/dataset/aa480723-f78a-4a47-b026-0b485b58ccd9) | Заклади культури: 286 записів з lat/lon; 1 точка поза межами (lon 30.8815). |
| [culture/landmarks.geojson.gz](culture/landmarks.geojson.gz) | 1233 | 374.0 КіБ | Kyiv City GIS — KYIV_API/landmarks | Пам'ятки (1 233 полігони) з назвою, датуванням, статусом, адресою та координатами. Окремого набору на data.gov.ua не знайдено. |

### Освіта (`education/`)

Дитячі садки, школи, спортивні школи, заклади профосвіти.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [education/kindergartens_2026.json.gz](education/kindergartens_2026.json.gz) | 555 | 225.1 КіБ | [Дані про заклади дошкільної освіти міста Києва](https://data.gov.ua/dataset/fdd99776-db0a-481f-ad99-94241d6026bd) | 555 закладів дошкільної освіти за 2026 рік (period_start=2026); координати в contacts.address.lat/lon. |
| [education/schools_2019.xlsx](education/schools_2019.xlsx) | — | 44.7 КіБ | [Перелік закладів загальної середньої освіти міста Києва](https://data.gov.ua/dataset/69aad4c3-7d20-43af-a627-876d219fc13b) | Знімок 2019 року (XLSX): назва, адреса, директор, телефони. Без координат. |
| [education/sport_schools.json](education/sport_schools.json) | 101 | 65.8 КіБ | [Перелік спортивних шкіл у місті Києві](https://data.gov.ua/dataset/783d3035-1aa6-4bc8-b8ce-6e2eccd55ecd) | Спортивні школи (101 запис з lat/lng). |
| [education/vet_providers.csv](education/vet_providers.csv) | 18 | 17.4 КіБ | [Дані про заклади професійної (професійно-технічної) освіти м. Києва](https://data.gov.ua/dataset/bf4220a7-289a-43c1-83a1-d731934932d1) | Заклади профосвіти (18 записів), без координат. |

### Торгівля (`trade/`)

Тимчасові споруди та об'єкти торгівлі.

| Файл | Записів | Розмір | Джерело | Примітка |
| --- | ---: | ---: | --- | --- |
| [trade/temporary_structures.csv.gz](trade/temporary_structures.csv.gz) | 3048 | 89.8 КіБ | [Дані про розміщення тимчасових споруд для провадження підприємницької діяльності](https://data.gov.ua/dataset/2913745d-1dbd-44fe-a5d7-1e616a837ae8) | 3 048 рядків: власник, тип, площа, паспорт прив'язки. Колонки lat/lon присутні, але порожні у 100% рядків; координати є лише в trade_objects_*. |
| [trade/temporary_structures_participation.csv.gz](trade/temporary_structures_participation.csv.gz) | 1982 | 59.7 КіБ | [Дані про розміщення тимчасових споруд для провадження підприємницької діяльності](https://data.gov.ua/dataset/2913745d-1dbd-44fe-a5d7-1e616a837ae8) | 1 982 рядки за договорами пайової участі. Колонки lat/lon присутні, але порожні у 100% рядків. |
| [trade/trade_objects_free.geojson.gz](trade/trade_objects_free.geojson.gz) | 878 | 51.8 КіБ | [Дані про об'єкти та засоби торгівлі (пересувної, сезонної тощо)](https://data.gov.ua/dataset/72f3f18f-b357-4cbc-bb31-ee321553624f) (+1) | Об'єкти торгівлі/тимчасові споруди зі статусом 'Вільно' (878 точок). |
| [trade/trade_objects_auctioned.geojson.gz](trade/trade_objects_auctioned.geojson.gz) | 3 | 745 Б | [Дані про об'єкти та засоби торгівлі (пересувної, сезонної тощо)](https://data.gov.ua/dataset/72f3f18f-b357-4cbc-bb31-ee321553624f) (+1) | Об'єкти торгівлі/тимчасові споруди, виставлені на аукціон (3 точки). |
| [trade/trade_objects_leased.geojson.gz](trade/trade_objects_leased.geojson.gz) | 366 | 31.8 КіБ | [Дані про об'єкти та засоби торгівлі (пересувної, сезонної тощо)](https://data.gov.ua/dataset/72f3f18f-b357-4cbc-bb31-ee321553624f) (+1) | Об'єкти торгівлі/тимчасові споруди з укладеним договором (366 точок). |

## Відомі особливості та аномалії

- **Шари без координат:** `trade/temporary_structures.csv.gz` (3 048 рядків), `trade/temporary_structures_participation.csv.gz` (1 982), `amenities/green_removal_acts.csv.gz` (43 287) і `amenities/waste_landfills.csv` (3) мають колонки lat/lon, але вони порожні у 100% рядків. Для торгівлі координати є в `trade/trade_objects_*.geojson.gz` (1 247 точок); решту потрібно геокодувати за адресою.
- **`amenities/playgrounds_all.csv.gz`:** координати заповнені лише у 979 із 2 997 рядків; 2 016 порожні, 2 нечислові, 5 поза межами Києва (наприклад, lat=lon=50.49954; 49.36/23.53). Для картування краще `amenities/playgrounds_sport.json` (1 164 записи, усі з координатами).
- **`amenities/waste_containers.csv.gz`:** 6 746 із 6 796 рядків мають координати; 49 порожні, 1 поза межами Києва.
- **`culture/cultural_institutions.csv`:** 286 записів, 1 точка поза межами Києва (lon 30.8815).
- **Межі ETL `lat 50.2–50.6`, `lon 30.2–30.8`** — це евристика, а не межа міста. У повних шарах за неї виходять 2 із 11 районів, 5 із 211 403 будівель і 3 із 3 239 зупинок GIS (max lat 50.6205). У `culture/landmarks.geojson.gz` 1 об'єкт із 1 233 має `geometry: null`. Для симуляційного пакета ці записи збережені; ETL-валідація має або приймати їх, або свідомо відкидати.
- **`amenities/green_removal_acts.csv.gz`:** 43 287 рядків, але без координат — це журнал видалення зелених насаджень, а не просторовий шар.

## Недоступні шари

Станом на дату збору ці API не віддали дані: хост `gisserver.kyivcity.gov.ua` не резолвиться (NXDOMAIN), а відповідних сервісів немає на production-хості `gis.kyivcity.gov.ua`. Посилання на набори збережено для повторної спроби.

| Набір | Причина |
| --- | --- |
| [Перелік муніципальних пляжів Києва](https://data.gov.ua/dataset/01913668-a2ff-408a-ac62-e1293251a14d) | HTTP 404 на production-хості gis.kyivcity.gov.ua; оригінальний хост gisserver.kyivcity.gov.ua не резолвиться (NXDOMAIN). |
| [Велосипедна мережа Києва](https://data.gov.ua/dataset/d2e37023-5012-4b7c-a401-22f761340d4e) | Хост gisserver.kyivcity.gov.ua не резолвиться (NXDOMAIN); сервіс velomap відсутній на production-хості. |
| [Дані про розміщення пунктів надання психологічної допомоги та соціальної підтримки](https://data.gov.ua/dataset/4450a56d-8047-4009-bbc5-49bf9f83e3c6) | Хост gisserver.kyivcity.gov.ua не резолвиться (NXDOMAIN); сервіс Mental_map відсутній на production-хості. |
| [Дані про перекриття та ремонти доріг у місті Києві](https://data.gov.ua/dataset/b39c8c08-8c81-4305-aacf-e8e7baa2581b) | Хост gisserver.kyivcity.gov.ua не резолвиться (NXDOMAIN); сервіс Перекриття відсутній на production-хості. |
| [Дані про доступність будівель для осіб з інвалідністю та інших маломобільних груп населення](https://data.gov.ua/dataset/c4e62e28-be19-452d-ad54-e807ef27fb49) | Хост gisserver.kyivcity.gov.ua не резолвиться (NXDOMAIN); сервіс Map_of_avaibility відсутній на production-хості. |
| Окремого київського набору з координатами закладів охорони здоров'я не знайдено | У каталозі data.gov.ua знайдено лише набори про медичне обладнання/ліки без координат; healthcareInstitutionsAccessibility входив би до недоступного сервісу Map_of_avaibility. |

## Як перезавантажити

З каталогу `apps/kyiv-etl`:

```powershell
python scripts/fetch_simulation_data.py
```

Окремий шар: `python scripts/fetch_simulation_data.py --only buildings`. Скрипт перезаписує вибрані файли та оновлює `manifest.json`. Повторний запуск на тих самих даних має давати ті самі SHA-256 (для gzip використовується `mtime=0`).

## Ліцензія

Набори з `data.gov.ua` — Creative Commons Attribution (CC BY 4.0), якщо на сторінці набору не зазначено інше. Шари без окремої сторінки на `data.gov.ua` взяті з офіційного міського GIS і позначені в `manifest.json`. При публікації результатів посилайтеся на розпорядників даних (КМДА / Київська міська рада).
