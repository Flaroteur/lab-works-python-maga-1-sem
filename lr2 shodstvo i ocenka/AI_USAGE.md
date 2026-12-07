# AI_USAGE — ЛР 2 «Сходство и оценка качества»

## Где и как использовался ИИ

### Код этапа Б
ИИ генерировал/дописывал следующий код этапа Б (после этапа А):
- `src/lab2_similarity/threshold.py` — подбор порога `review_required`.
- `src/lab2_similarity/metrics.py` — матрица ошибок, precision, recall, F1, доля неопределённых.
- `src/lab2_similarity/profile.py` — замеры wall time / peak memory (100/1000/5000).
- Оптимизация кэша n-грамм (`cached_ngrams` в `features.py`, использование в `comparison.py`) — ускорение ≈×44.8 на повторяющемся коде, score не меняется.
- `src/lab2_similarity/cli.py` — JSON-отчёт по корпусу, ошибки строк без traceback.

### Тесты
ИИ участвовал в генерации тестов этапа Б:
- `tests/test_threshold.py`, `tests/test_metrics.py`, `tests/test_profile.py`, `tests/test_contract.py`.
- Дополнение матрицы сценариев §9 плана (16 сценариев).

### Документация
- этот файл (`AI_USAGE.md`)
- `README.md` — разделы установки, контракта, допущений, примеров, ограничений.
- `REPORT.md` — траектория, уровень, анализ ошибок, профилирование, оптимизация, выполненные требования, команды проверки, измерения, известные ограничения, гиты, подготовка к защите.

### Профилирование и оптимизация
- Скрипт замеров `profile.py` (seed = 42, 3 запуска, медиана/среда).
- Кэш токенных 3-грамм (`cached_ngrams`) — ускорение ≈×44.8 на повторяющемся коде, score не меняется.

### CLI
- JSON-отчёт по всему корпусу, exit 0, ошибки строк collection без traceback.

## Что проверялось вручную / автоматически (не ИИ)
- `python -m pytest -q` → 83 passed.
- `python -m compileall -q src` — без ошибок.
- Запуск CLI: `python -m lab2_similarity.cli tests\fixtures\corpus.jsonl` → JSON-отчёт, exit 0.
- Битая строка в JSONL → в `errors`, не traceback.
- `git diff` — проверка diff перед коммитом (коммит не сделан, показан пользователю на шаге 8.4).
- Отсутствие запрещённых зависимостей (только stdlib + pytest dev), отсутствие ветвления `if analyzer_id == ...` / `isinstance` по классам в сервисе сравнения.

## Что НЕ сделано
- Углубление (Pydantic, HTTP/ORM, ML, детектор ИИ, метаклассы, дескрипторы).
- Обработка `FileNotFoundError` в CLI.
- Чистая установка в `.venv-clean` и импорт — недоступна из-за TLS/CA-проблемы со скачиванием setuptools (`pip install -e .` требует `--no-build-isolation`).
