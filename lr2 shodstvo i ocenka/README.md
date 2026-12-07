# ЛР 2 «Сходство и оценка качества» — анализатор сходства сдач

Пакет `src/lab2_similarity/` версии `0.2.0` измеряет сходство между сдачами одного программного задания: токенизация исходного кода (`tokenize`), токенные 3-граммы, сходство Жаккара, второй метод сравнения через AST с нормализацией имён, сравнение пар с исключением self-match и работ разных заданий, подбор порога `review_required`, матрица ошибок и метрики (precision, recall, F1, доля неопределённых), профилирование wall time / peak memory.

Траектория: Python Core; Уровень: основной. Только stdlib + pytest (dev).

## Установка и запуск

```powershell
# Установка пакета (из корня репозитория)
python -m pip install .

# При ошибке TLS / CA-сертификатов (build-зависимости не скачиваются):
python -m pip install . --no-build-isolation

# Прогон тестов
python -m pytest -q

# CLI: JSON-отчёт по корпусу
python -m lab2_similarity.cli tests\fixtures\corpus.jsonl
```

CLI принимает один аргумент — путь к `corpus.jsonl`, печатает JSON-отчёт в stdout и возвращает exit 0 при успехе.

## Контракт

- `compare(a: CorpusEntry, b: CorpusEntry, method: str = "token") -> SimilarityResult` — синхронное сравнение двух сдач одного задания.
- `compare_corpus(entries: list[CorpusEntry], method: str = "token") -> list[PairComparison]` — топ-k пар одного задания (без self-match, без работ других заданий).
- Методы: `"token"` (Jaccard по токенным 3-граммам) и `"ast"` (структурное сравнение AST с нормализацией имён). Неизвестный метод → `SimilarityError(code="unknown_method")`.

Модели (все `frozen` dataclasses):
- `CorpusEntry` — `submission_id`, `student_id`, `assignment_id`, `family_id`, `text`, `code`, `origin`, `timestamp`.
- `PairComparison` — `submission_id_a`, `submission_id_b`, `assignment_id`, `derivation_relation`, `template_only`, `score`, `evidence`, `template_info`, `method`.
- `SimilarityResult` — `analyzer_id`, `analyzer_version`, `score` (float | None), `similarity` (float | None), `rubric_feedback`, `evidence`.
- `Evidence` — `field` (`"text"` | `"code"`), `start`, `end` (1-based, inclusive, от исходного содержимого).

Коды ошибок (`SimilarityError` с атрибутом `code`):
- `empty_features` — оба признака пустые (объединение 3-грамм = 0).
- `syntax_error` — код не распарсился `ast.parse` (метод `ast`).
- `self_match` — сравнение работы с самой собой.
- `assignment_mismatch` — работы разных `assignment_id`.
- `unknown_method` — запрошен несуществующий метод.

`score` — мера сходства признаков, не вердикт о плагиате. При пустом объединении 3-грамм `score = None` (`null` в JSON), а не `0.0` — «недостаточно данных».

## Допущения о корпусе

Учебный корпус синтетический: 36 сдач (3 задания × 12), 10 студентов (S1..S10), 12 семейств (F1..F12), 44 пары, 9 пар с `template_only=True` (`tests/fixtures/corpus.jsonl`, `tests/fixtures/pairs.jsonl`). Поля `family_id`, `derivation_relation` и `template_only` описывают происхождение работ, а не вердикт о плагиате. Семейства разделены на настройку (F1..F6) и оценку (F7..F12, DG-12) без утечки.

## Переиспользование ЛР 1

Чтение JSONL и валидация построены на коде ЛР 1 через импорт:
- `lab1_intake.parsing.parse_line` — разбор строки JSONL.
- `lab1_intake.validation.validate_record` — валидация записи.
- `lab1_intake.errors` — доменные ошибки валидации.
- Модель `Evidence` — диапазоны исходных строк (1-based, inclusive).

## Примеры

Успешный импорт:
```powershell
python -m lab2_similarity.cli tests\fixtures\corpus.jsonl
```
→ JSON-отчёт в stdout, exit 0.

Конфликтный случай (битая строка в JSONL):
```powershell
python -m lab2_similarity.cli tests\fixtures\invalid.jsonl
```
→ битая строка попадает в раздел `errors` отчёта, выполнение не прерывается, traceback не выводится (JSON-ошибка, не traceback).

## Ограничения

- Углубление не выполнялось: только основной уровень траектории Python Core (Pydantic, HTTP/ORM, ML-библиотеки, детектор ИИ не используются).
- Корпус синтетический: 36 выдуманных сдач, не реальные работы студентов; данные не репрезентативны.
- `score` ≠ нарушение: любое высокое сходство требует ручной проверки (`review_required`).
- Отдельная обработка `FileNotFoundError` в CLI не реализована (если файл не найден — JSON-ошибка, не traceback).
