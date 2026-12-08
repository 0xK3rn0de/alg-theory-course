# Детектор плагиата и система поиска нечетких дубликатов текстов

Курсовая работа по теме *«Практическое использование вероятностных алгоритмов»*.

Приложение сравнивает тексты и ищет дубликаты в базе, используя реализованные
с нуля (чистый Python) вероятностные алгоритмы:

| Алгоритм | Назначение | Модуль |
|---|---|---|
| **MinHash** | Вероятностная оценка коэффициента Жаккарда по сигнатурам из M универсальных хеш-функций `h(x) = (a·x + b) mod p`, p = 2⁶¹ − 1 | `core_engine/minhash.py` |
| **SimHash** | 64-битный локально-чувствительный отпечаток (взвешенные счётчики битов), расстояние Хэмминга через XOR | `core_engine/simhash.py` |
| **Рабин–Карп** | Поиск заимствованных фрагментов полиномиальным кольцевым хешем; Las Vegas вариант с точной посимвольной проверкой (без ложных срабатываний) | `core_engine/rabin_karp.py` |
| **Exact Jaccard** | Детерминированный эталон для оценки погрешности вероятностных методов | `core_engine/exact_jaccard.py` |
| **LSH-индекс** | Единственная вероятностная структура данных: banding-техника (M = b·r), кандидаты по совпадению хотя бы одной полосы; S-кривая P = 1 − (1 − sʳ)ᵇ | `core_engine/lsh.py` |

## Архитектура

```text
plagiarism_detector/
├── core_engine/          # Независимое алгоритмическое ядро (чистый Python + numpy не обязателен)
├── web_app/              # Django 5 + DRF: Web UI, REST API, PostgreSQL через ORM
│   ├── config/           # Настройки (подключение к БД из переменных окружения)
│   └── detector/         # Модели, сервисный слой, API, шаблоны (Bootstrap 5 + Chart.js)
├── desktop_app/          # PySide6: вкладки «Документы / Сравнение / Поиск / Эксперименты»,
│                         # подсветка QTextCharFormat, графики matplotlib (FigureCanvasQTAgg)
├── tests/                # pytest + pytest-django (98 тестов)
├── Dockerfile
└── docker-compose.yml    # сервисы: db (PostgreSQL 15) и web (Django)
```

Ядро полностью отделено от интерфейсов: Django и PySide6 лишь вызывают
`core_engine`. Desktop-клиент работает через REST API, а при недоступности
сервера автоматически переключается на локальное ядро (сравнение и эксперименты).

## Модели данных (PostgreSQL)

- `Document` — документ + `shingle_size`, `simhash_value` (BigInteger), `minhash_signature` (ArrayField)
- `LSHBucket` — бакет полосы: `band_index`, `bucket_hash`, M2M на документы
- `ComparisonResult` — метрики парного сравнения + `matched_spans` (JSON) + время
- `ExperimentResult` — результаты синтетических экспериментов для графиков

## REST API

| Метод | Путь | Назначение |
|---|---|---|
| GET / POST | `/api/documents/` | Список / загрузка (текст или `.txt`/`.md` файл) |
| GET / DELETE | `/api/documents/<id>/` | Документ / удаление с очисткой LSH-бакетов |
| POST | `/api/compare/` | Парное сравнение (2 текста или 2 id) с метриками и подсветкой |
| POST | `/api/search/` | Поиск дубликатов: LSH против полного перебора O(N) |
| POST | `/api/benchmark/` | Прогон лаборатории экспериментов |
| GET | `/api/experiments/`, `/api/experiments/<id>/`, `/api/comparisons/` | История |

Веб-страницы: `/` (база), `/compare/` (инспектор), `/search/` (дубликаты), `/benchmark/` (3 графика Chart.js).

## Запуск через Docker Compose

```bash
docker compose up --build
```

- Web: http://127.0.0.1:8000 (миграции применяются автоматически)
- PostgreSQL 15: на хосте публикуется порт **5433** (внутри сети контейнер `web` обращается к `db:5432`).
  Смена порта хоста: `DB_HOST_PORT=5544 docker compose up`. Порт 5433 выбран потому, что 5432 на машине
  разработчика почти всегда занят локально установленным PostgreSQL.
- Каталог проекта монтируется в контейнер (`.:/app`), но если изменения в коде внутри контейнера
  не видны, пересоздайте сервис: `docker compose up -d --force-recreate web`.
- Тестовый корпус для проверки: `docs/test_documents/` (10 текстов, см. руководство, раздел 10.4).

## Локальный запуск Web

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# PostgreSQL должен быть запущен; создать базу:
#   CREATE USER plagiarism_user WITH PASSWORD 'plagiarism_pass' CREATEDB;
#   CREATE DATABASE plagiarism_db OWNER plagiarism_user;

python web_app/manage.py migrate
python web_app/manage.py runserver 127.0.0.1:8000
```

Переменные окружения: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`,
`DB_HOST`, `DB_PORT`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`.

## Локальный запуск Desktop (PySide6)

```bash
pip install PySide6 matplotlib requests
python desktop_app/main.py http://127.0.0.1:8000
```

Без аргумента клиент использует `http://127.0.0.1:8000`. Если сервер недоступен,
сравнение и эксперименты выполняются локально через `core_engine`
(загрузка в базу PostgreSQL при этом недоступна и приложение сообщит об этом).

## Тесты

```bash
pip install pytest pytest-django
python -m pytest tests/ -v
```

98 тестов покрывают: препроцессор и k-шинги (граничные случаи), математические
свойства алгоритмов (идентичные тексты → 1.0 / 0; различные → ~0; погрешность
MinHash при M=256 в пределах 1/√M), LSH (идентичные и похожие — в одном бакете,
различные — нет), Рабин–Карп (все вхождения без ложных срабатываний) и все
эндпоинты REST API.

## Гиперпараметры (по умолчанию)

`k=3` (шинг по словам, `k=5` по символам), `M=128` (хеш-функции MinHash),
`b=16, r=8` (LSH), окно Рабина–Карпа `W=8`, `seed=42`.
