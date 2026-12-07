# AI_USAGE.md — ЛР 3 «Конкурентная обработка и состояние системы»

Документ фиксирует, где и как использовался ИИ при выполнении лабораторной, и что проверено вручную.
Язык: русский, UTF-8.

## Где использовался ИИ

ИИ-агент привлекался на следующих этапах:

1. **Планирование.** Составлен атомарный план `PLAN-LR3.md` (фазы 0–8, DG-гейты, матрица обязательных проверок §9, Definition of Done §13).
2. **Генерация кода модулей пакета `src/lab3_executor/`:** `models.py`, `errors.py`, `queue.py`, `adapter.py`, `executor.py`, `repository.py`, `repository_memory.py`, `repository_sqlite.py`, `idempotency.py`, `cli.py`, `measure.py`, `__init__.py`, `__main__.py`.
3. **Генерация тестов `tests/`:** `test_queue.py`, `test_executor.py`, `test_adapter.py`, `test_repository_memory.py`, `test_repository_sqlite.py`, `test_idempotency.py`, `test_contract.py`, `test_cli.py`, `test_measure.py`, `conftest.py`.
4. **Генерация документов этой папки:** `README.md`, `AI_USAGE.md`, `REPORT.md`.

## Что проверено вручную (не только тестами)

- `python -m pytest -q` — **121 passed** (все тесты зелёные; подтверждено запуском).
- `python -m compileall -q src` — **без ошибок** (подтверждено).
- `python -m pip install -e . --no-build-isolation` — пакет устанавливается (подтверждено; в этой среде build-изоляция требует сети/TLS, поэтому используется `--no-build-isolation`).
- Импорт `lab3_executor` (версия `0.3.0`) из `src/` и работа в чистом venv — пакет устанавливается и импортируется; чистый venv требует setuptools/сеть (особенность среды, не пакета).
- CLI демо: `submit` → JSON со статусом `pending`; `analyze` → JSON со статусами; `status` → JSON со статусом; `report` → JSON отчёта или ошибка `not_found` (без traceback).
- `python -m lab3_executor measure ...` — замеры wall time / throughput / ошибок отрабатывают без ошибок; результаты записаны в `REPORT.md`.
- Проверено отсутствие `eval`/`exec` в адаптерах.
- Проверено отсутствие `if analyzer_id == ...` / `isinstance` в центральном сервисе — расширение анализаторов только через реестр фабрик (`REGISTRY`/`register`/`create` из ЛР 1).
- Доменные модели неизменяемые (`frozen=True`); входные данные не мутируются.

## Что не делалось (и не проверялось)

- Углубление не выполнялось: входные точки, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы, дескрипторы не используются.
- Восстановление прерванной CLI-обработки и конкурентная запись SQLite с повторами не сделаны (отнесены к углублению, `PLAN-LR3.md` §11).
- Тестовые фикстуры только синтетические; реальные данные студентов, токены, пароли не используются.
- Исходные задания (`*.md`, `*.pdf` в папке `lr3 vipolnenie i sosto9nie/`) не менялись.
