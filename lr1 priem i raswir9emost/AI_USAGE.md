# AI_USAGE — ЛР 1

## Где использовался ИИ

### Генерация кода этапа Б
ИИ генерировал следующий код (этап Б, после этапа А):
- `service.py` — метод `analyze`, `AnalyzeResult`
- `registry.py` — реестр фабрик анализаторов
- `analyzers/length.py` — `LengthAnalyzer`
- `analyzers/template.py` — `TemplateAnalyzer`
- `analyzers/base.py` — базовый протокол `Analyzer`
- `sources.py` — `JsonlSource`/`InMemorySource`
- `models.py` — `Assignment`, `Evidence`, `AnalysisReport`, `AnalysisContext`

### Генерация тестов
- `tests/test_analyzers.py` — 8 тестов
- `tests/test_contract.py` — 4 контрактных теста
- `tests/test_sources.py` — 3 теста закрытия ресурса

### Документация
- этот файл (`AI_USAGE.md`)
- `REPORT.md` — полное обновление
- `README.md` — раздел «Установка и запуск»

## Что проверялось вручную / автоматически (не ИИ)
- все прогоны `python -m pytest -q` (39 passed)
- `python -m compileall -q src` — без ошибок
- демо CLI на `tests\fixtures\valid.jsonl` и `invalid.jsonl`
- чистый venv `.venv-clean`: установка и импорт `lab1_intake.__version__` → `0.1.0`
- `git diff` — проверка diff перед коммитом
- отсутствие `if analyzer_id == ...` / `isinstance` в `service.py`

## Что НЕ сделано
- углубление (entry points, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM, метаклассы, дескрипторы)
- обработка `FileNotFoundError` в CLI
