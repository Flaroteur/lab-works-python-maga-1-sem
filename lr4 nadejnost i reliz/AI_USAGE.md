# AI_USAGE.md — ЛР 4 «Надёжность интеллектуального сервиса и релиз»

Документ фиксирует, где и как использовался ИИ при выполнении лабораторной, и что проверено вручную.
Язык: русский, UTF-8.

## Где использовался ИИ

ИИ-агент привлекался на следующих этапах:

1. **Фиксация контракта по DG (перед кодом).** Модели (`JobAttempt`, `TeacherDecision`, `ExecutionSummary`), классификация `PermanentError`/`TransientError`, стратегия повторов (`retry_call`, backoff, jitter через `random.Random(seed)`), две точки crash (`crash_after_compute`, `crash_after_save`), политика восстановления (`recover_unstructured` → `recover_unfinished`), структурированное логирование (`struct_log`), плагин-интерфейс (`PluginProtocol`, `analyze_all`), решение преподавателя (`create_decision`, валидация `rationale` при `policy_violation`). Решения зафиксированы в разделе «Контракт и допущения» `README.md`.
2. **Генерация модулей пакета `src/lab4_release/`:** `models.py`, `errors.py`, `retry.py`, `crash_points.py`, `recovery.py`, `logging_struct.py`, `plugins.py`, `diagnostic.py`, `repository.py`, `repository_sqlite.py`, `teacher_decision.py`, `cli.py`, `backup_restore.py`, `measure.py`, `__init__.py`, `__main__.py`. Только стандартная библиотека; сторонние пакеты не добавлялись.
3. **Генерация тестов `tests/` (test-first):** `test_retry.py`, `test_crash_points.py`, `test_recovery.py`, `test_logging_struct.py`, `test_plugins.py`, `test_repository_sqlite.py` (ЛР-4 часть), `test_teacher_decision.py`, `test_backup_restore.py`, `test_measure.py` (ЛР-4 часть), `test_cli.py` (ЛР-4 часть), `test_demo_scenario.py`, фикстуры `conftest.py` (ЛР-4 часть).
4. **Подготовка документов этой папки:** `README.md`, `AI_USAGE.md`, `REPORT.md`.

## Что проверено вручную (не только тестами)

Команды из блока «Окружение/проверки»:

- `python --version` → `Python 3.12.8`; `python -m pytest --version` → `pytest 9.1.0`.
- `python -m pytest -q` → `179 passed in 5.85s` (все тесты зелёные).
- `python -m compileall -q src` → без ошибок (exit 0).
- `python -m build --version` → `build 1.6.1`; `python -m build --wheel` → `Successfully built lab1_intake-0.1.0-py3-none-any.whl` (69 183 байт).
- Чистый venv: `python -m venv --clear .venv-clean`; `.\.venv-clean\Scripts\python -m pip install dist\lab1_intake-0.1.0-py3-none-any.whl` → `Successfully installed lab1-intake-0.1.0`; импорт из каталога ВНЕ репозитория → `outside: 0.4.0 no_issue`; версии при импорте: `0.1.0 0.2.0 0.3.0 0.4.0`; `python -m lab4_release cli --help` → exit 0, список подкоманд.
- Обход `CURL_CA_BUNDLE`: `Remove-Item Env:CURL_CA_BUNDLE` перед pip-командами (первоначальная ошибка `pip install build`: `Could not find a suitable TLS CA certificate bundle, invalid path: C:\Program Files\PostgreSQL\16\ssl\certs\ca-bundle.crt`).

Ручной CLI-прогон (реальный вывод):

- `submit ... --idempotency-key demo` → `{"jobs": [{"job_id": "s1", "status": "pending"}, ...]}`.
- `analyze ...` → в stderr JSON-логи `attempt_started`/`attempt_finished` (`correlation_id`, `job_id`, `attempt_no`, `status`, `duration_ms`, `error_code`, `analyzer_version`); в stdout `{"by_status": {"succeeded": 3}, "total_retries": 1}`.
- `report s1` → `{"analyzer_id": "length", "analyzer_version": "1.0.0", ...}` (score null, evidence с 1-based строками).
- `teacher-decision --report-id r-1 --teacher-id t-1 --outcome no_issue --rationale ok` → JSON решения.
- Ошибки: `status nope` → `{"code": "not_found", ...}`, exit 1; `policy_violation` без `rationale` → JSON-ошибка, exit 1; traceback не печатается.

## Что не делалось (и не проверялось)

- Не запускались сдачи студентов: код из JSONL не исполняется, оценка «ИИ vs не ИИ» не даётся.
- Не использовались `eval`/`exec` ни в плагинах, ни в анализаторах.
- Не использовались реальные данные студентов, токены, пароли, ключи; все фикстуры синтетические.
- Исходные задания (`*.md`, `*.pdf` в папке `lr4 nadejnost i reliz/`) не менялись.
- Углубление не выполнялось: совместимость plugin API между версиями, миграция данных, durable очередь, outbox, canary-оценка не делались.

## Ограничения вывода ИИ

- Числа замеров (`wall_ms`, `throughput_per_s`) взяты из реального прогона `compare_modes` (`time.perf_counter`), а не оценены ИИ.
- Имена тестов в `REPORT.md` сверены через `grep` по `tests/` (реальные файлы тестов), а не взяты из плана памяти.
- Проверка установки wheel вне исходного каталога проведена вручную (`.venv-clean`); отдельного pytest-теста на установку wheel нет — это отражено в `REPORT.md` как ограничение.
