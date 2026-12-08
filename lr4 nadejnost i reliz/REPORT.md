# REPORT.md — ЛР 4 «Надёжность интеллектуального сервиса и релиз»

## Траектория и уровень

- Траектория: **Python Core** (только стандартная библиотека + pytest в dev-зависимостях).
- Уровень: **основной**. Углубление (совместимость plugin API между версиями, миграция данных, durable очередь, outbox, canary-оценка) **не выполнялось**.
- Пакет: `lab4_release` версии `0.4.0` под `src/lab4_release/`.
- Проект: один проект `lab1-intake` (корневой `pyproject.toml`, `where=["src"]` подхватывает все четыре пакета автоматически; `pyproject.toml` не менялся). Имя дистрибутива wheel — `lab1_intake-0.1.0`, а не `lab4_release-0.4.0` (подтверждённое DG-2 плана).
- Dev-зависимость: `pytest>=8`. Новых рантайм-зависимостей не добавлено (только stdlib).

## Выполненные требования

### Этап А — отказы и восстановление

| Требование | Реализация (модуль) |
|---|---|
| Классификация permanent/transient ошибок | `src/lab4_release/errors.py`: `PermanentError(retryable=False)`, `TransientError(retryable=True)`, `RecoveryError` с полями `code`, `message` |
| max_attempts, backoff, jitter с управляемой генерацией | `src/lab4_release/retry.py`: `retry_call`, экспоненциальный backoff, `random.Random(jitter_seed)` |
| Две точки crash (после вычисления / после сохранения) | `src/lab4_release/crash_points.py`: `crash_after_compute`, `crash_after_save` (`RecoveryError`) |
| Обнаружение unfinished и политика восстановления | `src/lab4_release/recovery.py`: `recover_unfinished(repo, policy="retry"|"fail")`; оригинал не перезаписывается |
| Не более одного канонического отчёта на job | `src/lab4_release/repository_sqlite.py`: флаг `canonical_report_written`, атомарная запись в одной транзакции, rollback при ошибке |
| Структурированные логи без секретов | `src/lab4_release/logging_struct.py`: `struct_log` JSON с полями `correlation_id`, `job_id`, `attempt_no`, `status`, `duration_ms`, `error_code`, `analyzer_version`; полей `text`/`code`/`token` нет |
| Сводка по статусам, времени, повторам | `src/lab4_release/diagnostic.py`: `diagnostic_report()` → `by_status`, `total_retries` |
| Ошибающийся плагин не ломает остальные сдачи | `src/lab4_release/plugins.py`: `PluginProtocol`, `FailingPlugin`, `analyze_all` (collect-errors) |

### Этап Б — релиз и ручной разбор

| Требование | Реализация (модуль) |
|---|---|
| `TeacherDecision` отдельно от `AnalysisReport` | `src/lab4_release/models.py`: `TeacherDecision` (frozen, `outcome ∈ {no_issue, needs_clarification, policy_violation}`, `rationale` обязателен при `policy_violation`) |
| Решение только преподавателя/CLI | `src/lab4_release/teacher_decision.py`: `create_decision`; в `plugins.py`/`diagnostic.py` импорта этого модуля нет |
| История решений (нет UNIQUE на `report_id`) | `src/lab4_release/repository_sqlite.py`: таблица `teacher_decisions` без `UNIQUE(report_id)` |
| CLI: 8 подкоманд | `src/lab4_release/cli.py`: `submit`, `analyze`, `status`, `report`, `teacher-decision`, `backup`, `restore`, `resume`; ошибки — JSON в stderr без traceback |
| backup/restore SQLite с проверкой целостности | `src/lab4_release/backup_restore.py`: `backup`, `restore`, `check_integrity` (`PRAGMA integrity_check`) |
| Измерения wall time / throughput / ошибок | `src/lab4_release/measure.py`: `synthetic_submissions(24)`, `measure_run`, `compare_modes` |
| Сборка wheel и установка вне исходного каталога | `python -m build --wheel` → `dist\lab1_intake-0.1.0-py3-none-any.whl`; установка в `.venv-clean`, импорт вне репозитория |
| Демонстрационный сценарий | `tests/test_demo_scenario.py`: `test_demo_scenario`, `test_demo_policy_violation_requires_rationale`, `test_demo_two_decisions_are_history` |

## Команды проверки

Все команды запускаются из корня репозитория (пути с пробелами в кавычках).

| Команда | Ожидаемый / реальный результат |
|---|---|
| `python --version` | `Python 3.12.8` |
| `python -m pytest --version` | `pytest 9.1.0` |
| `python -m pytest -q` | `179 passed in 5.85s` |
| `python -m compileall -q src` | exit 0 (без ошибок) |
| `python -m build --version` | `build 1.6.1` |
| `python -m build --wheel` | `Successfully built lab1_intake-0.1.0-py3-none-any.whl` (69 183 байт) |
| `python -m venv --clear .venv-clean` + `.\.venv-clean\Scripts\python -m pip install dist\lab1_intake-0.1.0-py3-none-any.whl` | `Successfully installed lab1-intake-0.1.0` |
| импорт `lab4_release` из каталога ВНЕ репозитория | `outside: 0.4.0 no_issue`; версии `0.1.0 0.2.0 0.3.0 0.4.0` |
| `python -m lab4_release cli --help` | exit 0, список 8 подкоманд |
| Обход TLS: `Remove-Item Env:CURL_CA_BUNDLE` перед `pip install build` | устраняет ошибку `Could not find a suitable TLS CA certificate bundle... C:\Program Files\PostgreSQL\16\ssl\certs\ca-bundle.crt` (переменная не хранится в репозитории) |

Ручной CLI-прогон:

| Команда | Вывод |
|---|---|
| `submit tests\fixtures\valid.jsonl --db <tmp> --analyzer-id length --config-hash cfg --idempotency-key demo` | `{"jobs": [{"job_id": "s1", "status": "pending"}, {"job_id": "s1", "status": "pending"}, {"job_id": "s2", "status": "pending"}]}` |
| `analyze tests\fixtures\valid.jsonl --db <tmp> --analyzer-id length` | stderr: JSON-логи `attempt_started`/`attempt_finished`; stdout: `{"by_status": {"succeeded": 3}, "total_retries": 1}` |
| `report s1 --db <tmp>` | `{"analyzer_id": "length", "analyzer_version": "1.0.0", ...}` (score null, evidence с 1-based строками) |
| `teacher-decision --report-id r-1 --teacher-id t-1 --outcome no_issue --rationale ok --db <tmp>` | JSON решения |
| `status nope --db <tmp>` | `{"code": "not_found", ...}`, exit 1, traceback не печатается |
| `teacher-decision ... --outcome policy_violation` без `--rationale` | JSON-ошибка, exit 1 |

## Результаты измерений

### Модель нагрузки

- 24 синтетические сдачи (`s-001`…`s-024`), идентификаторы и текст детерминированы; `AiDeclaration(used=False, description=None)`; реальные данные студентов не используются.
- Анализатор `length` из реестра `lab1_intake.registry`.
- workers = 3 (`ThreadPoolExecutor`); задержек и сетевых вызовов нет; время измеряется `time.perf_counter()`.
- `throughput_per_s = total / wall_s`.

### Числа (один прогон)

| Режим | wall_ms | throughput_per_s | ошибки |
|---|---|---|---|
| sequential | 0.16 | 153158.9 | 0 |
| concurrent (workers=3) | 1.95 | 12281.9 | 0 |

### Вывод

На тривиальном анализаторе накладные расходы пула потоков больше выигрыша параллелизма; конкурентный режим полезен при реальной задержке источника/зависимости. Это не сравнение «быстрее/медленнее» в общем — отсутствие выигрыша на этой нагрузке является корректным, подтверждённым измерениями результатом.

## Матрица обязательных проверок (§9 плана PLAN-LR4.md)

| # | Сценарий | Тест / проверка | ✅ | Реальный результат |
|---|---|---|---|---|
| 1 | Permanent ошибка не повторяется | `tests/test_retry.py::test_permanent_not_retried` | ✅ | 1 вызов, исключение сразу (`code=PERMANENT`) |
| 2 | Transient ошибка повторяется до max_attempts | `tests/test_retry.py::test_transient_retried` | ✅ | результат на последней попытке, 3 вызова при `max_attempts=3` |
| 3 | Исчерпание повторов | `tests/test_retry.py::test_attempts_exhausted` | ✅ | ровно `max_attempts` вызовов, затем исключение |
| 4 | Crash после вычисления (точка 1) | `tests/test_crash_points.py::test_crash_after_compute` | ✅ | `RecoveryError(code="crash_after_compute")`; попытка `running` без `finished_at` остаётся в репозитории |
| 5 | Crash после сохранения (точка 2) | `tests/test_crash_points.py::test_crash_after_save` | ✅ | `RecoveryError(code="crash_after_save")`; попытка не перезаписана |
| 6 | Восстановление после перезапуска | `tests/test_recovery.py::test_recover_unfinished` | ✅ | unfinished найдена, добавлена `pending`-попытка `attempt_no+1`, оригинал не изменён |
| 7 | Один канонический отчёт | `tests/test_repository_sqlite.py::test_single_canonical_report` | ✅ | повторный `save_report` с тем же ключом → `False`, одна строка в `reports` |
| 8 | Логи без секретов | `tests/test_logging_struct.py::test_no_secrets` | ✅ | JSON со всеми полями; ключей `text`/`code`/`token`/`submission` нет |
| 9 | Ошибающийся плагин изолирован | `tests/test_plugins.py::test_failing_plugin_isolated` | ✅ | 1 отчёт + 2 ошибки, остальные сдачи обработаны нормально |
| 10 | Анализатор не создаёт TeacherDecision | `tests/test_plugins.py::test_analyzer_no_teacher_decision` и `tests/test_cli.py::test_analyzer_no_teacher_decision` | ✅ | модуль `plugins.py` не содержит `TeacherDecision`/`create_decision`; `list_decisions` пуст |
| 11 | `rationale` при `policy_violation` | `tests/test_teacher_decision.py::test_rationale_required` | ✅ | `ValueError` при пустом `rationale`; CLI → exit 1, JSON-ошибка |
| 12 | История решений | `tests/test_teacher_decision.py::test_decision_history` | ✅ | два разных решения на один `report_id` сохраняются |
| 13 | Backup/restore | `tests/test_backup_restore.py::test_backup_restore` | ✅ | данные после restore совпадают с исходными; `PRAGMA integrity_check = ok` |
| 14 | Wheel установка вне исходного каталога | ручная проверка `.venv-clean` | ✅ | `pip install dist\lab1_intake-0.1.0-py3-none-any.whl` проходит, импорт `0.4.0` вне репозитория; отдельного pytest-теста нет (ручная проверка протокола воспроизводимости) |
| 15 | Измерения wall time/throughput | `tests/test_measure.py::test_measure_compare_modes` | ✅ | sequential 0.16 ms / 153158.9 задач/с; concurrent 1.95 ms / 12281.9 задач/с; 0 ошибок |

Итого: **15 из 15 сценариев выполнены**, сценарий 14 — ручная проверка без отдельного теста (отмечено честно).

Также пройдены тесты демо-сценария: `tests/test_demo_scenario.py::test_demo_scenario`, `::test_demo_policy_violation_requires_rationale`, `::test_demo_two_decisions_are_history`.

## Сценарии отказов

- **Crash в точке 1** (после вычисления, до сохранения): `crash_after_compute` поднимает `RecoveryError(code="crash_after_compute")`; попытка со статусом `running` без `finished_at` остаётся в репозитории и обнаруживается при следующем запуске.
- **Crash в точке 2** (после сохранения, до подтверждения `succeeded`): `crash_after_save` поднимает `RecoveryError(code="crash_after_save")`; запись не перезаписывается, канонический отчёт не дублируется.
- **Исчерпание повторов**: transient-ошибка повторяется ровно `max_attempts` раз, затем исключение; вызывающая сторона фиксирует попытку как `failed`.
- **Permanent ошибка**: не повторяется (1 вызов, исключение сразу).
- **Недоступная зависимость**: моделируется как `TransientError` (`error_factory` в `FailingPlugin` возвращает `TransientError("недоступная зависимость")`); `analyze_all` собирает исключение, остальные сдачи не ломаются.
- **Повторная запись результата**: `save_report` с тем же `idempotency_key` — второй вызов возвращает `False`, в таблице `reports` одна строка (`canonical_report_written`).
- **Секреты в логах**: `struct_log` не принимает поля `text`/`code`/`token`; `test_no_secrets` подтверждает отсутствие секретных данных в JSON-логе.
- **Плагин**: `FailingPlugin` бросает `PermanentError`/`TransientError` на отдельных сдачах; ошибка одного плагина не прерывает обработку остальных (collect-errors).
- **TeacherDecision / политика**: анализатор не может создать `TeacherDecision`; `policy_violation` без непустого `rationale` → `ValueError` (CLI: exit 1, JSON-ошибка); два разных решения на один `report_id` сохраняются как история.

## Схема данных и переходы job

### Таблицы (файл SQLite по умолчанию `.lab4_release.db`)

**jobs**
| Поле | Тип | Примечание |
|---|---|---|
| `job_id` | TEXT PK | идентификатор задания (= `submission_id`) |
| `submission_id` | TEXT NOT NULL | |
| `submission_hash` | TEXT NOT NULL | хеш сдачи (`hash_submission`) |
| `analyzer_id` | TEXT NOT NULL | идентификатор анализатора из реестра ЛР 1 |
| `config_hash` | TEXT NOT NULL | хеш конфигурации анализа |
| `status` | TEXT NOT NULL | `pending` / `running` / `succeeded` / `failed` |
| `attempt_no` | INTEGER NOT NULL | |
| `created_at`, `started_at`, `finished_at` | REAL | |
| `error` | TEXT | код ошибки |
| `idempotency_key` | TEXT UNIQUE | ключ идемпотентности постановки |
| `canonical_report_written` | INTEGER DEFAULT 0 | флаг единственного канонического отчёта |

**attempts**
| Поле | Тип | Примечание |
|---|---|---|
| `attempt_id` | TEXT PK | |
| `job_id` | TEXT NOT NULL | |
| `attempt_no` | INTEGER NOT NULL | |
| `status` | TEXT NOT NULL | `running` / `succeeded` / `failed` |
| `started_at`, `finished_at` | REAL | |
| `duration_ms` | INTEGER | |
| `error_code` | TEXT | |
| `analyzer_version` | TEXT | |
| `correlation_id` | TEXT NOT NULL | сквозной идентификатор обработки сдачи |

**reports**
| Поле | Тип | Примечание |
|---|---|---|
| `job_id` | TEXT PK | один отчёт на job |
| `report_json` | TEXT NOT NULL | сериализованный `AnalysisReport` |

**teacher_decisions**
| Поле | Тип | Примечание |
|---|---|---|
| `decision_id` | TEXT PK | |
| `report_id` | TEXT NOT NULL | без `UNIQUE` — история решений |
| `teacher_id` | TEXT NOT NULL | |
| `outcome` | TEXT NOT NULL | `no_issue` / `needs_clarification` / `policy_violation` |
| `rationale` | TEXT NOT NULL | обязателен при `policy_violation` |
| `created_at` | REAL NOT NULL | |

### Переходы статуса job

`pending` → `running` → `succeeded` | `failed`

- При `crash` попытка остаётся `running` без `finished_at`.
- `recover_unfinished(policy="retry")`: добавляет новую `pending`-попытку с `attempt_no + 1`, корреляция сохраняется; оригинал не изменён.
- `recover_unfinished(policy="fail")`: добавляет `failed`-попытку с `error_code="recovery_failed"`.
- Канонический отчёт один на job (`reports.job_id` PK + `canonical_report_written`); диагностика неудачных попыток — в `attempts`.

## Воспроизводимость (запуск другим человеком в чистом окружении)

1. `python --version` → `Python 3.12.8` (≥3.11).
2. Из корня репозитория: `python -m pip install -e ".[dev]"`.
3. Сборка wheel: `python -m build --wheel` → `dist\lab1_intake-0.1.0-py3-none-any.whl`.
   - Если `pip install build` падает с `Could not find a suitable TLS CA certificate bundle, invalid path: C:\Program Files\PostgreSQL\16\ssl\certs\ca-bundle.crt` — выполнить `Remove-Item Env:CURL_CA_BUNDLE` и повторить (переменная окружения среды, не из репозитория).
4. Чистое окружение: `python -m venv --clear .venv-clean`; `.\.venv-clean\Scripts\python -m pip install dist\lab1_intake-0.1.0-py3-none-any.whl` → `Successfully installed lab1-intake-0.1.0`.
5. Из каталога ВНЕ репозитория:
   - `python -c "import lab4_release; print(lab4_release.__version__)"` → `outside: 0.4.0 no_issue`; версии импортов `0.1.0 0.2.0 0.3.0 0.4.0`.
   - `python -m lab4_release cli --help` → exit 0, список подкоманд.
6. Проверки: `python -m pytest -q` → `179 passed in 5.85s`; `python -m compileall -q src` → exit 0.

Реальный результат получен в этой среде (см. блок «Команды проверки» и ручной CLI-прогон выше).

## Сценарий защиты (10–15 мин)

1. **Сквозной демо-сценарий:** студент сдаёт работу из `tests\fixtures\valid.jsonl` (`submit` → JSON со статусами `pending`) → `analyze` → отчёт (`report`, `analyzer_id="length"`) → преподаватель принимает решение (`teacher-decision --outcome no_issue --rationale ...`) → студент получает отчёт с решением. Покрыто тестом `test_demo_scenario`.
2. **Crash и восстановление:** симуляция остановки в точках `crash_after_compute` / `crash_after_save`; после перезапуска `recover_unfinished` находит unfinished-попытку и применяет политику (`retry` → новая `pending` попытка `attempt_no+1`; `fail` → `failed` с `error_code="recovery_failed"`).
3. **Ручное решение преподавателя:** `teacher-decision --report-id s1 --teacher-id t-1 --outcome policy_violation --rationale ...` → JSON решения; без `--rationale` → exit 1 с JSON-ошибкой. Два решения на один отчёт — история (`test_decision_history`, `test_demo_two_decisions_are_history`).
4. **Результаты измерений:** sequential 0.16 ms / 153158.9 задач/с, concurrent 1.95 ms / 12281.9 задач/с, 0 ошибок; вывод о накладных расходах потоков на тривиальном анализаторе.

**Одно архитектурное решение:** разделение `TeacherDecision` и `AnalysisReport`. `AnalysisReport` — итог работы анализатора, один канонический отчёт на job (таблица `reports`, `canonical_report_written`). `TeacherDecision` — решение человека (таблица `teacher_decisions` без `UNIQUE(report_id)`, история версий), создаётся только преподавателем через CLI; анализатор не имеет права выставлять `outcome`. Ответственность за анализ и за решение преподавателя не смешана, что закрывает требование «анализатор не создаёт TeacherDecision».

**Один механизм Python:** неизменяемая история через `frozen` dataclass (`JobAttempt`, `TeacherDecision`, `ExecutionSummary`) + `dataclasses.replace` для создания новой версии попытки при сборе ошибок и восстановлении (оригинал не мутируется; `test_recover_unfinished` проверяет, что оригинал не изменился). Дополнительно: jitter детерминирован через `random.Random(seed)` вместо глобального `random`, что делает задержки повторов воспроизводимыми в тестах (`test_jitter_deterministic`).

**Локальное изменение требования (пример правила с тестом):** требование «при `policy_violation` `rationale` обязателен и непустой» добавлено локально в `TeacherDecision.__post_init__` (`ValueError("при policy_violation rationale не должен быть пустым")`) и покрыто тестом `tests/test_teacher_decision.py::test_rationale_required` (а также CLI-сценарием `test_teacher_decision_rationale_required` / `test_demo_policy_violation_requires_rationale`). Это пример того, как меняется правило рубрики и сразу добавляется тест на новое правило.

## Известные ограничения

- Масштаб: 24 синтетических сдачи, один локальный процесс, файл SQLite; не нагружался параллелизмом более 3 воркеров.
- Модель доступа: локальный CLI, один экземпляр, нет доступа по сети/HTTP (по траектории Python Core).
- Нет безопасного исполнения кода сдач: код из JSONL не запускается, выводы анализатора — по рубрике и `evidence`, `score` ≠ вердикт о плагиате/ИИ-авторстве.
- Имя дистрибутива wheel — `lab1_intake-0.1.0` (одна корневая сборка на четыре пакета, DG-2), а не `lab4_release-0.4.0`.
- Окружение: `CURL_CA_BUNDLE` блокирует `pip install build` до удаления переменной (`Remove-Item Env:CURL_CA_BUNDLE`); переменная не хранится в репозитории.
- Измерения сделаны на тривиальном анализаторе `length` без задержек — не являются общим выводом о параллелизме.
- Отдельного pytest-теста на установку wheel вне исходного каталога нет — проверка ручная (протокол воспроизводимости, см. выше).
- Промежуточный коммит `fb47bc4 lab4-stage-a: отказы и восстановление`, тег `lab4-stage-a` (27 файлов, 1834 строки); итоговый коммит/тег `lab4` — на этапе сдачи.

## Связанные документы

- `PLAN-LR4.md` — атомарный план выполнения (DG-гейты, шаги, матрица проверок §9, Definition of Done §13).
- `ЛР_4_Надёжность_и_релиз.md` / `.pdf` — исходное задание (источник истины, не править).
- `README.md` — установка, CLI, plugin API, backup/restore, допущения.
- `AI_USAGE.md` — где использовался ИИ, что проверено вручную.
- `src/lab1_intake/`, `src/lab2_similarity/`, `src/lab3_executor/` — база переиспользования ЛР 1–3.
