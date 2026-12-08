# План выполнения ЛР 4 — «Надёжность интеллектуального сервиса и релиз»

**Формат:** атомарные шаги для ИИ-агента. Каждый шаг: `цель → вход (что прочитать) → решение → действие → проверка → артефакт`.
**Область:** этап А + этап Б, **основной уровень**, траектория **Python Core** по умолчанию. Углубление не трогаем без явного запроса.
**Источник задания:** `ЛР_4_Надёжность_и_релиз.md` (и PDF) в этой же папке.
**База:** готовые ЛР 1 (`src/lab1_intake/`), ЛР 2 (`src/lab2_similarity/`), ЛР 3 (`src/lab3_executor/`), теги `lab1`, `lab2`, `lab3`.

---

## 0. Правила работы агента

1. Выполнять шаги строго по порядку. Не переходить к шагу `N+1`, пока не пройдена проверка шага `N`.
2. Перед каждым маркером **DG (decision gate)** остановиться и спросить пользователя. Не принимать решение молча.
3. Ни один шаг не должен создавать файлы вне папки `lr4 nadejnost i reliz/` и `src/`, если это явно не разрешено пользователем.
4. Не запускать код из сдач. Не читать `.env`, ключи, реальные работы студентов. Тестовые фикстуры — только синтетические.
5. Не добавлять зависимости «на всякий случай». Для траектории Core — только stdlib + pytest (dev).
6. Результат каждого шага — реальный файл или реально прошедшая команда. «Сделано мысленно» не считается.
7. Сохранять исходные данные неизменными: никаких `strip()`/мутаций по месту на входных объектах.
8. В конце каждой фазы показывать пользователю краткий отчёт: что сделано, что проверено, что осталось.

---

## 1. Жёсткие ограничения из задания (держать в голове)

| Ограничение | Где в задании | Как соблюдать |
|---|---|---|
| Постоянные ошибки не повторяются автоматически; временные — с ограничением popыток | Этап А | классификация `permanent`/`transient`, `max_attempts` |
| `max_attempts`, `backoff` и `jitter` с управляемой генерацией для тестов | Этап А | модуль `retry.py`, детерминированный `jitter` через seed |
| Повторная запись результата должна быть идемпотентной (тайм-аут не гарантирует, что внешняя операция не выполнилась) | Этап А | запись через `idempotency_key` или проверку существующего отчёта |
| Остановка после вычисления до сохранения и после сохранения до подтверждения; после перезапуска обнаружение незавершённой попытки и политика восстановления | Этап А | две точки crash, журнал в SQLite, не перезаписывать историю |
| Для одного job не более одного канонического итогового отчёта; отдельные попытки могут хранить диагностические результаты | Этап А | флаг `canonical_report_written`, таблица `attempts` |
| Структурированные журналы: `correlation_id`, `job_id`, `attempt_no`, `status`, `duration_ms`, `error_code`, `analyzer_version`; не записывать полный код сдачи, токены, секреты | Этап А | модуль `logging_struct.py`, JSON-логи |
| Сводка: число заданий по статусам, время обработки, число повторов | Этап А | `summary()` в репозитории или лог-анализаторе |
| Python Core: восстановление CLI-конвейера по SQLite-журналу, диагностический отчёт, ошибающийся plugin, не портит остальные сдачи, сохранение позиции обработки | Этап А, Python Core | `cli.py` с `--resume`, `plugins/`, `diagnostic_report()` |
| TeacherDecision отдельно от AnalysisReport: `decision_id`, `report_id`, `teacher_id`, `outcome`, `rationale`, `created_at`; outcome: `no_issue` / `needs_clarification` / `policy_violation` | Этап Б | dataclass-модель, таблица `teacher_decisions` |
| При `policy_violation` требуется непустое `rationale`; два разных решения сохраняются как история, а не теряются при перезаписи | Этап Б | валидация, версия решения или таблица без `UNIQUE` на `report_id` |
| Демонстрационный сценарий: студент → AI-декларация → анализ → решение преподавателя → отчёт студенту | Этап Б | скрипт `demo_scenario.py` или тест |
| Python Core: собрать wheel, проверить установку вне исходного каталога, CLI, примеры конфигурации, описание plugin API, команды backup/restore SQLite | Этап Б, Python Core | `python -m build`, `pip install dist/*.whl`, `backup.py`/`restore.py` |
| Crash в двух указанных точках, исчерпание повторов, permanent ошибка, недоступная зависимость, повторная запись результата, отсутствие секретов в логах | Обязательные проверки | тесты с управляемыми событиями, не случайные `sleep` |
| Анализатор не создаёт TeacherDecision | Обязательные проверки | разделение ответственности, тест |
| Другой студент/преподаватель запускает релиз по README в чистом окружении; команды и результат сохраняются | Обязательные проверки | `.venv-clean`, `pip install dist/*.whl`, протокол воспроизводимости |
| Измерения: wall time, throughput, число ошибок (последовательный vs конкурентный) | Обязательные проверки | скрипт замеров, модель нагрузки |

---

## 2. Что должно получиться (целевое дерево)

```
<корень репозитория>/
├── pyproject.toml            # проект lab1-intake, где=["src"], dev=[pytest], build=[build]
├── .gitignore                # __pycache__, .venv*, .pytest_cache, dist, *.egg-info, *.db, *.whl
├── src/
│   ├── lab1_intake/          # ЛР 1 (уже есть)
│   ├── lab2_similarity/      # ЛР 2 (уже есть)
│   ├── lab3_executor/        # ЛР 3 (уже есть)
│   └── lab4_release/         # DG-0: имя пакета, версия 0.4.0
│       ├── __init__.py       # __version__ = "0.4.0", реэкспорт публичных имён
│       ├── models.py         # JobAttempt, TeacherDecision, ExecutionSummary
│       ├── errors.py         # PermanentError, TransientError, RecoveryError
│       ├── retry.py          # max_attempts, backoff, jitter, управляемая генерация
│       ├── crash_points.py   # две точки остановки: после вычисления, после сохранения
│       ├── recovery.py       # обнаружение незавершённой попытки после перезапуска, политика восстановления
│       ├── logging_struct.py # структурированные JSON-логи (correlation_id, ...)
│       ├── plugins.py        # плагин-интерфейс, ошибающийся плагин для тестов
│       ├── diagnostic.py     # диагностический отчёт, сводка по статусам
│       ├── repository.py     # интерфейс JobRepositoryExtended
│       ├── repository_sqlite.py  # SQLite реализация с таблицами jobs, attempts, reports, teacher_decisions
│       ├── cli.py            # submit, analyze, status, report, teacher-decision, backup, restore, resume
│       ├── backup_restore.py # backup/restore SQLite файла
│       └── measure.py        # замеры wall time / throughput / ошибок
└── tests/
    ├── conftest.py           # фикстуры: job, transient/permanent ошибки, события, временная БД
    ├── test_models.py
    ├── test_errors.py
    ├── test_retry.py
    ├── test_crash_points.py
    ├── test_recovery.py
    ├── test_logging_struct.py
    ├── test_plugins.py
    ├── test_diagnostic.py
    ├── test_repository_sqlite.py
    ├── test_cli.py
    ├── test_backup_restore.py
    ├── test_contract.py      # в-memory и SQLite по одному контракту
    ├── test_measure.py       # измерения
    └── test_demo_scenario.py # сквозной демо-сценарий

lr4 nadejnost i reliz/
├── README.md                 # установка, запуск, допущения, plugin API, backup/restore
├── AI_USAGE.md               # где использовался ИИ, что проверено вручную
└── REPORT.md                 # траектория, уровень, измерения, ограничения, сценарии отказов
```

**DG-0.** Подтвердить имя пакета `lab4_release` и траекторию. По умолчанию: **Python Core** (SQLite + CLI + wheel). Решите: один проект `lab1-intake` с четырьмя пакетами под `src/`? По умолчанию — да.

---

## 3. Фаза 0 — Разведка (без написания кода)

**Цель:** убрать неопределённость до первого коммита.

### 3.1 Прочитать исходники задания
- **Вход:** `ЛР_4_Надёжность_и_релиз.md` целиком; при расхождениях — PDF.
- **Действие:** выписать все проверяемые требования из §§ «Приёмка этапа А», «Обязательные проверки», «Итоговый комплект», «Защита».
- **Проверка:** список содержит: permanent/transient классификация, max_attempts, backoff, jitter, идемпотентная запись, две точки crash, восстановление после перезапуска, не более одного канонического отчёта, структурированные логи, сводка, TeacherDecision (3 outcome), непустой rationale при policy_violation, история решений, CLI teacher-decision, wheel, backup/restore, reproducibility, crash в двух точках, исчерпание повторов, отсутствие секретов в логах, анализатор не создаёт TeacherDecision.
- **Артефакт:** none (наблюдение, позже в `REPORT.md`).

### 3.2 Проверить артефакты ЛР 1–3 (что переиспользуем)
- **Вход:** `src/lab1_intake/`, `src/lab2_similarity/`, `src/lab3_executor/`.
- **Действие:** определить, какие части переиспользуются (`Submission`, `AnalysisReport`, `AnalysisJob`, `JobStatus`, `hash_submission`, `IntakeService`, `SqliteJobRepository`, `ThreadPoolExecutor`).
- **Проверка:** список пригодного кода фиксируется в `README.md` разделом «Переиспользование ЛР 1–3».
- **Артефакт:** запись в README.

### 3.3 DG-1 — зависимости и окружение
- **Вопрос пользователю:** «Все фикстуры — синтетические. Подтвердить только stdlib + pytest (dev), библиотек «на всякий случай» не добавлять?»
- **Проверка:** пользователь подтвердил.
- **Артефакт:** none.

### 3.4 DG-2 — пакет, траектория, структура проекта
- **DG-2a:** подтвердить `lab4_release` и Core по умолчанию.
- **DG-2b:** один проект `lab1-intake` с четырьмя пакетами под `src/`? По умолчанию — да.
- **Проверка:** траектория зафиксирована в `REPORT.md` строкой `Траектория: Python Core; Уровень: основной`.

### 3.5 Проверить окружение
- **Команды:**
  - `python --version` (3.11+)
  - `git status --short` (чистое/понимание изменений)
  - `python -m pytest --version`
  - `python -m build --version` (для wheel на этапе Б; если нет — установить на шаге 7.6)
- **Проверка:** версия Python ≥3.11; git-репозиторий есть.
- **Артефакт:** none.

---

## 4. Фаза 1 — Фиксация контракта (решения до кода)

**Цель:** чтобы агент не переписывал модель после написания тестов. Каждое решение — строка в README.

### 4.1 Модели (DG-3)
| Модель | Поля | Правило |
|---|---|---|
| `JobAttempt` | `attempt_id`, `job_id`, `attempt_no`, `status`, `started_at`, `finished_at`, `duration_ms`, `error_code`, `analyzer_version`, `correlation_id` | frozen dataclass |
| `TeacherDecision` | `decision_id`, `report_id`, `teacher_id`, `outcome`, `rationale`, `created_at` | frozen dataclass; `outcome ∈ {no_issue, needs_clarification, policy_violation}`; при `policy_violation` `rationale` непустой |
| `ExecutionSummary` | `total_jobs`, `by_status: dict[str, int]`, `total_duration_ms`, `total_retries` | frozen dataclass |

- **Решение DG-3:** `TeacherDecision` создаётся только через CLI/преподавателя, анализатор не имеет права её формировать.
- **Решение DG-4:** для одного job не более одного канонического итогового отчёта; попытки хранятся отдельно в таблице `attempts`.
- **Решение DG-5:** два разных TeacherDecision на один `report_id` сохраняются как история (нет `UNIQUE` на `report_id` в таблице решений).
- **Проверка:** решения записаны; пользователь не возражает.

### 4.2 Классификация ошибок (DG-6)
| Тип | Примеры | Повторять? |
|---|---|---|
| `permanent` | неверная схема, недопустимый код, невалидный JSON | Нет |
| `transient` | временная недоступность зависимости, сетевой тайм-аут | Да, до `max_attempts` |

- **Решение DG-6:** `PermanentError` и `TransientError` как доменные исключения с `code`, `message`, `retryable: bool`.
- **Проверка:** зафиксировано в README.

### 4.3 Стратегия повторов (DG-7)
- `max_attempts` — максимальное число попыток для transient ошибок.
- `backoff` — экспоненциальная задержка между попытками.
- `jitter` — случайное смещение, управляемое через `random.seed()` для детерминированных тестов.
- Тайм-аут не гарантирует, что внешняя операция не выполнилась → повторная запись результата должна быть идемпотентной.
- **Решение DG-7:** `retry_call(func, max_attempts, backoff, jitter, retryable_exceptions)` в модуле `retry.py`.
- **Проверка:** тест: transient ошибка повторяется `max_attempts` раз, затем `TransientError` исчерпан; permanent ошибка не повторяется.

### 4.4 Точки crash и восстановление (DG-8)
- Точка 1: после вычисления, до сохранения результата.
- Точка 2: после сохранения, до подтверждения (записи статуса `succeeded`).
- После перезапуска: обнаружение незавершённой попытки (статус `running` без `finished_at`), применение политики восстановления (повтор или маркировка как `failed`).
- **Решение DG-8:** `crash_points.py` с функциями `crash_after_compute()` и `crash_after_save()`; `recovery.py` с `recover_unfinished()`.
- **Проверка:** тест: после симуляции crash в точке 1 повторный запуск обнаруживает попытку и применяет политику.

### 4.5 Структурированное логирование (DG-9)
- Поля лога: `correlation_id`, `job_id`, `attempt_no`, `status`, `duration_ms`, `error_code`, `analyzer_version`.
- Не записывать: полный код сдачи, токены, секреты.
- **Решение DG-9:** `logging_struct.py` с `struct_log(event, **fields)` → JSON в stdout/file.
- **Проверка:** тест: лог содержит все поля, не содержит `submission.text` или `submission.code`.

### 4.6 Плагин-интерфейс (DG-10)
- Интерфейс плагина: `analyze(submission, context) -> AnalysisReport`.
- Ошибающийся плаugin для тестов — бросает `TransientError` или `PermanentError`, не портит остальные сдачи.
- **Решение DG-10:** `plugins.py` с `PluginProtocol` и `FailingPlugin` для тестов.
- **Проверка:** тест: ошибающийся плагин не ломает обработку других сдач.

### 4.7 Итог фазы
- **Артефакт:** `README.md` с разделами «Контракт и допущения».
- **Проверка:** агент может ответить на вопрос «что такое correlation_id, max_attempts, canonical отчёт, TeacherDecision» не заглядывая в код.

---

## 5. Фаза 2 — Каркас пакета

### 5.1 `pyproject.toml`
- **Действие:** обновить корневой `pyproject.toml` — пакет `lab4_release` версии `0.4.0` под `src/`, dev=`["pytest>=8"]`, build=`["build"]` (для wheel на этапе Б).
- **DG-11:** вопрос — общий проект `lab1-intake` с четырьмя пакетами под `src/`? По умолчанию: да.
- **Проверка:** `python -c "import tomllib,pathlib; ..."` — разбор конфига без установки.

### 5.2 `.gitignore`
- **Действие:** добавить `*.whl`, `dist/`, `*.db`, `*.sqlite`.
- **Проверка:** `git status --short` не показывает мусора.

### 5.3 Пакет и пустые модули
- **Действие:** создать дерево из §2 с `__init__.py`; в `__init__.py` — `__version__ = "0.4.0"` и реэкспорт公開ых имён (`JobAttempt`, `TeacherDecision`, `Executor`, `JobRepository`).
- **Проверка:** `python -c "import lab4_release; print(lab4_release.__version__)"` → `0.4.0`.
- **Артефакт:** каркас.

### 5.4 Тестовая инфраструктура
- **Действие:** `tests/conftest.py` с фикстурами: `job_factory()`, `transient_error()`, `permanent_error()`, `temp_sqlite_db()`, `retry_config(max_attempts=3)`.
- **Проверка:** `python -m pytest -q` → `no tests ran` (выход 5 допустим) либо добавить smoke-тест.
- **Артефакт:** `tests/conftest.py`.

---

## 6. Фаза 3 — Этап А: Отказы и восстановление

### 6.1 `models.py` — модели попытки и решения
- **Действие:** `JobAttempt` frozen dataclass; `TeacherDecision` frozen dataclass с валидацией `outcome` и `rationale`; `ExecutionSummary` frozen dataclass.
- **Проверка:** попытка изменить поле вызывает `FrozenInstanceError`; `TeacherDecision` с `policy_violation` и пустым `rationale` → `ValueError`.
- **Артефакт:** `models.py`, `tests/test_models.py`.

### 6.2 `errors.py` — классификация ошибок
- **Действие:** `PermanentError(Exception)` с `retryable=False`; `TransientError(Exception)` с `retryable=True`; `RecoveryError(Exception)`. Все с `code`, `message`.
- **Проверка:** `python -c "from lab4_release.errors import PermanentError, TransientError; print(PermanentError('x').retryable, TransientError('x').retryable)"` → `False True`.
- **Артефакт:** `errors.py`, `tests/test_errors.py`.

### 6.3 `retry.py` — max_attempts, backoff, jitter
- **Действие:** `retry_call(func, max_attempts, backoff_base, jitter_seed, retryable_exceptions)`: экспоненциальный backoff, jitter через `random.Random(jitter_seed)`, PermanentError не повторяется, TransientError повторяется до `max_attempts`.
- **DG-12:** jitter детерминирован через seed для воспроизводимости тестов.
- **Проверка:** тест: transient ошибка с `max_attempts=3` → 3 вызова, затем исключение; permanent ошибка → 1 вызов, исключение сразу.
- **Артефакт:** `retry.py`, `tests/test_retry.py`.

### 6.4 `crash_points.py` — две точки остановки
- **Действие:** `crash_after_compute(job_id, attempt_no)` — симуляция остановки после вычисления, до сохранения; `crash_after_save(job_id, attempt_no)` — после сохранения, до подтверждения. Функции поднимают `RecoveryError` или вызывают `os._exit` (для тестов — через управляемое событие, не реальный kill).
- **Проверка:** тест: обе точки генерируют discoverable состояние в репозитории.
- **Артефакт:** `crash_points.py`, `tests/test_crash_points.py`.

### 6.5 `recovery.py` — восстановление после перезапуска
- **Действие:** `recover_unfinished(repo) -> list[JobAttempt]`: ищет job со статусом `running` без `finished_at`; применяет политику: повтор (`retry`) или маркировка как `failed`. Не перезаписывает историю.
- **Проверка:** тест: после «перезапуска» (новый экземпляр репозитория на том же `.db`) unfinished попытка найдена и обработана по политике.
- **Артефакт:** `recovery.py`, `tests/test_recovery.py`.

### 6.6 `logging_struct.py` — структурированные логи
- **Действие:** `struct_log(event: str, correlation_id: str, job_id: str, attempt_no: int, status: str, duration_ms: int, error_code: str|None, analyzer_version: str|None)` → JSON строка. Поля `submission.text`, `submission.code`, токены, секреты не включаются.
- **Проверка:** тест: вывод валидный JSON, содержит все требуемые поля, не содержит секретных данных.
- **Артефакт:** `logging_struct.py`, `tests/test_logging_struct.py`.

### 6.7 `plugins.py` — плагин-интерфейс и ошибающийся плагин
- **Действие:** `PluginProtocol` с `analyze(submission, context) -> AnalysisReport`; `FailingPlugin` бросает `TransientError`/`PermanentError`; основной исполнитель ловит ошибки плагина и не прерывает обработку остальных сдач (collect-errors).
- **Проверка:** тест: `FailingPlugin` на одной сдаче не ломает обработку других.
- **Артефакт:** `plugins.py`, `tests/test_plugins.py`.

### 6.8 `diagnostic.py` — диагностический отчёт и сводка
- **Действие:** `diagnostic_report(repo) -> dict`: число заданий по статусам, время обработки, число повторов, список проблемных job с `correlation_id` и `error_code`.
- **Проверка:** тест: сводка содержит ключи `by_status`, `total_duration_ms`, `total_retries`.
- **Артефакт:** `diagnostic.py`, `tests/test_diagnostic.py`.

### 6.9 Тесты этапа А — приёмка
- **Действие:** тесты по обязательным проверкам: crash в двух точках, исчерпание повторов, permanent ошибка, недоступная зависимость, повторная запись результата, отсутствие секретов в логах, анализатор не создаёт TeacherDecision. События/барьеры вместо случайных `sleep`.
- **Проверка:** `python -m pytest -q tests/test_retry.py tests/test_crash_points.py tests/test_recovery.py tests/test_logging_struct.py tests/test_plugins.py tests/test_diagnostic.py` → все зелёные.
- **Контрольная точка:** показать пользователю; коммит `git add -A && git commit -m "lab4-stage-a: отказы и восстановление"`; тег `lab4-stage-a`.
- **Проверка:** `git status --short` пуст; `git log -1 --oneline` содержит `stage-a`.
- **Артефакт:** коммит.

---

## 7. Фаза 4 — Этап Б: Релиз и ручной разбор

### 7.1 `repository_sqlite.py` — расширенная SQLite реализация
- **Действие:** таблицы `jobs`, `attempts`, `reports`, `teacher_decisions`; `idempotency_key` с уникальным ограничением; атомарная запись `succeeded` + отчёт в одной транзакции; rollback при ошибке сохранения; не более одного канонического отчёта на job.
- **Проверка:** тест: повторная запись того же результата не создаёт дубля канонического отчёта.
- **Артефакт:** `repository_sqlite.py`, `tests/test_repository_sqlite.py` (расширить).

### 7.2 `cli.py` — CLI интерфейс
- **Действие:** `argparse` с подкомандами: `submit`, `analyze`, `status`, `report`, `teacher-decision`, `backup`, `restore`, `resume`. `teacher-decision` принимает `report_id`, `teacher_id`, `outcome`, `rationale`; при `policy_violation` требуется непустой `rationale`. `resume` восстанавливает незавершённые попытки.
- **Проверка:** ручной прогон: `python -m lab4_release cli submit ...` → JSON; `teacher-decision` → JSON с решением.
- **Артефакт:** `cli.py`, `tests/test_cli.py`.

### 7.3 `backup_restore.py` — backup/restore SQLite
- **Действие:** `backup(db_path, backup_path)` — копирование `.db` файла; `restore(backup_path, db_path)` — восстановление. Проверка целостности после восстановления.
- **Проверка:** тест: backup → restore → данные совпадают с исходными.
- **Артефакт:** `backup_restore.py`, `tests/test_backup_restore.py`.

### 7.4 `teacher_decision.py` — логика решений преподавателя
- **Действие:** `create_decision(report_id, teacher_id, outcome, rationale) -> TeacherDecision`: валидация `outcome`, проверка `rationale` при `policy_violation`, сохранение как записи в таблице `teacher_decisions` (история, не перезапись). Анализатор не может вызвать эту функцию.
- **Проверка:** тест: `policy_violation` без `rationale` → `ValueError`; два решения на один `report_id` сохраняются.
- **Артефакт:** `teacher_decision.py`, `tests/test_teacher_decision.py` (или в test_cli).

### 7.5 `measure.py` — измерения надёжности
- **Действие:** замеры wall time, throughput, число ошибок для последовательного и конкурентного режима на одном наборе (20+ заданий). Модель нагрузки описана в отчёте.
- **Проверка:** скрипт отрабатывает без ошибок; результаты записываются в `REPORT.md`.
- **Артефакт:** `measure.py`, измерения в `REPORT.md`.

### 7.6 `build_wheel.py` / инструкция сборки wheel
- **Действие:** `python -m build` (или `python -m pip install build`); проверка установки `pip install dist/lab4_release-0.4.0-py3-none-any.whl` во временную директорию вне исходного каталога; импорт и базовая работа.
- **DG-13:** вопрос — использовать `python -m build` или `pip wheel`? По умолчанию: `python -m build`.
- **Проверка:** установка wheel в чистом venv проходит без ошибок.
- **Артефакт:** `dist/lab4_release-0.4.0-py3-none-any.whl`, запись в `REPORT.md`.

### 7.7 Демонстрационный сценарий
- **Действие:** скрипт `demo_scenario.py` или тест `test_demo_scenario.py`: студент отправляет работу с AI-декларацией → система анализирует → преподаватель читает основания и сохраняет `TeacherDecision` → студент получает отчёт и обратную связь. При `policy_violation` — непустой `rationale`.
- **Проверка:** сценарий проходит от начала до конца, все шаги проверяются asserts.
- **Артефакт:** `demo_scenario.py` или `test_demo_scenario.py`.

### 7.8 Этап Б — завершение
- **Проверка:** `python -m pytest -q` → все тесты зелёные.
- **Артефакт:** готовый код этапа Б.

---

## 8. Фаза 5 — Итоговая проверка и сдача

### 8.1 Полный прогон
- **Команды:**
  - `python -m pytest -q`
  - `python -m compileall -q src`
  - `python -m pip install -e .` (в dev-env)
  - `python -m venv .venv-clean` + `.\.venv-clean\Scripts\python -m pip install dist/lab4_release-0.4.0-py3-none-any.whl` + импорт `lab4_release`
  - `python -m lab4_release cli ...` — показать submit/analyze/status/report/teacher-decision
- **Проверка:** всё зелёное; пакет импортируется в чистом venv из wheel.

### 8.2 Воспроизводимость (чужой запуск)
- **Действие:** зафиксировать в `REPORT.md` команды, с которыми другой человек может установить релиз по `README.md` в чистом окружении, и результат (успех/ошибка).
- **Проверка:** README содержит пошаговые команды установки и запуска.
- **Артефакт:** запись в `REPORT.md`.

### 8.3 Документы
- **Действие:** дописать `README.md` (установка, CLI, plugin API, backup/restore, допущения, примеры), `AI_USAGE.md`, `REPORT.md` (траектория, уровень, выполненные требования, команды проверки, измерения wall time/throughput, сценарии отказов, известные ограничения).
- **Проверка:** в отчёте указано, что углубление не выполнялось; есть все разделы итогового комплекта (схема данных, переходы job, отчёт об экспериментах, сценарии отказов).
- **Артефакт:** `README.md`, `AI_USAGE.md`, `REPORT.md`.

### 8.4 Подготовка к защите
- **Действие:** сценарий защиты: сквозной сценарий (студент → преподаватель → отчёт), crash и восстановление, ручное решение преподавателя, результаты измерений. Объяснить одно архитектурное решение и один механизм Python. Внести локальное изменение требования (дополнительный критерий рубрики или новое правило шаблона) и показать тест.
- **Проверка:** демонстрация работает.
- **Ограничение:** durable очередь, outbox, canary-оценка — углубление, не сейчас.

### 8.5 Коммит
- **Действие:** `git add -A && git commit -m "lab4: надёжность, восстановление и релиз"`; `git tag lab4`.
- **Проверка:** `git status --short` пуст; тег есть.
- **Важно:** перед коммитом показать diff пользователю.
- **Артефакт:** коммит + тег.

---

## 9. Матрица обязательных проверок → тесты

| # | Сценарий из задания | Тест | Ожидаемый результат |
|---|---|---|---|
| 1 | Permanent ошибка не повторяется | `test_retry::test_permanent_not_retried` | 1 вызов, исключение сразу |
| 2 | Transient ошибка повторяется max_attempts | `test_retry::test_transient_retried` | `max_attempts` вызовов, затем исключение |
| 3 | Исчерпание повторов | `test_retry::test_attempts_exhausted` | статус `failed`, число попыток = `max_attempts` |
| 4 | Crash после вычисления (точка 1) | `test_crash_points::test_crash_after_compute` | попытка найдена при восстановлении, не потеряна |
| 5 | Crash после сохранения (точка 2) | `test_crash_points::test_crash_after_save` | попытка найдена, не перезаписывается |
| 6 | Восстановление после перезапуска | `test_recovery::test_recover_unfinished` | unfinished попытка обработана по политике |
| 7 | Не более одного канонического отчёта | `test_repository_sqlite::test_single_canonical_report` | повторная запись не создаёт дубля |
| 8 | Структурированный лог без секретов | `test_logging_struct::test_no_secrets` | JSON с требуемыми полями, нет `submission.text`/`code` |
| 9 | Ошибающийся плагин не ломает остальные | `test_plugins::test_failing_plugin_isolated` | другие сдачи обрабатываются нормально |
| 10 | TeacherDecision не создаётся анализатором | `test_cli::test_analyzer_no_teacher_decision` | анализатор не вызывает `create_decision` |
| 11 | policy_violation требует rationale | `test_teacher_decision::test_rationale_required` | `ValueError` при пустом rationale |
| 12 | История решений не перезаписывается | `test_teacher_decision::test_decision_history` | два решения на один report_id сохраняются |
| 13 | Backup/restore целостность | `test_backup_restore::test_backup_restore` | данные после restore совпадают с исходными |
| 14 | Wheel установка вне исходного каталога | `test_measure::test_wheel_install` (или отдельный тест) | `pip install *.whl` проходит, импорт работает |
| 15 | Измерения wall time/throughput | `test_measure::test_measure_runs` | замеры без ошибок, результаты в отчёте |

**Проверка перед сдачей:** прогнать эти сценарии по именам и отметить в `REPORT.md` галочками.

---

## 10. Что посмотреть / почитать (по моментам времени)

| Когда | Тема | Зачем |
|---|---|---|
| Перед 5.1 | `pyproject.toml`, `[build-system]`, `python -m build` | сборка wheel |
| Перед 6.3 | `random.Random(seed)`, `time.sleep`, экспоненциальный backoff | детерминированный jitter для тестов |
| Перед 6.4 | `os._exit`, `threading.Event` | симуляция crash без реального убийства процесса |
| Перед 6.5 | `sqlite3`, `SELECT ... WHERE status='running' AND finished_at IS NULL` | обнаружение unfinished попыток |
| Перед 6.6 | `json.dumps`, struktura логов | структурированное логирование |
| Перед 7.1 | `sqlite3`, транзакции, `UNIQUE` ограничения | схема БД, атомарная запись |
| Перед 7.2 | `argparse` подкоманды | CLI submit/analyze/status/report/teacher-decision |
| Перед 7.6 | `python -m build`, `pip install *.whl` | сборка и проверка wheel |
| Перед 8.2 | README пошаговые команды | воспроизводимость для другого человека |

Источник API-фактов: официальная документация Python (`sqlite3`, `argparse`, `random`, `json`, `concurrent.futures`, `build`), не память агента. При сомнении — `python -c "import inspect; print(inspect.signature(...))"`.

---

## 11. Чего НЕ делать

- Не использовать `eval`/`exec` для плагинов.
- Не повторять permanent ошибки автоматически.
- Не гарантировать, что тайм-аут означает отмену внешней операции (идемпотентная запись).
- Не перезаписывать историю TeacherDecision (два решения сохраняются).
- Не записывать в логи полный код сдачи, токены, секреты.
- Не использовать Pydantic, SQLAlchemy, FastAPI, HTTP, ORM, PostgreSQL — это чужие траектории (Backend).
- Не реализовывать durable очередь, outbox, canary-оценку (углубление).
- Не добавлять реальные токены, пароли, данные студентов.
- Не коммитить до показа diff'а пользователю.
- Не называть учебный прототип production-системой без проверки свойств надёжности.

---

## 12. Журнал рисков

| Риск | Как снизить |
|---|---|
| Дублирующий канонический отчёт после повтора | флаг `canonical_report_written`, проверка перед записью |
| Потеря unfinished попытки после перезапуска | журнал в SQLite, `recover_unfinished()` при старте |
| Секреты в логах | `logging_struct.py` без полей кода/токенов, тест на отсутствие |
| Плагин ломает всю пакетную обработку | collect-errors, обёртка try/except вокруг каждого плагина |
| Wheel не устанавливается в чистом venv | шаг 8.1 с `.venv-clean` и `dist/*.whl` |
| Jitter не детерминирован в тестах | `random.Random(seed)` вместо глобального `random` |
| Otro человек не может запустить релиз | пошаговые команды в README, проверка в `.venv-clean` |

---

## 13. Definition of Done

- [ ] `python -m pytest -q` — зелёный.
- [ ] `python -m compileall -q src` — без ошибок.
- [ ] Пакет ставится из `dist/*.whl` в `.venv-clean` и импортируется (`lab4_release`).
- [ ] Сценарии из §9 отмечены в `REPORT.md` галочками.
- [ ] Crash в двух точках, исчерпание повторов, permanent/transient ошибки, не более одного канонического отчёта — протестировано.
- [ ] TeacherDecision: непустой rationale при `policy_violation`, история решений, анализатор не создаёт решения — проверено.
- [ ] Структурированные логи без секретов — проверено.
- [ ] Backup/restore SQLite — проверено.
- [ ] Wheel собирается и устанавливается вне исходного каталога — проверено.
- [ ] Измерения wall time/throughput для последовательного и конкурентного режима записаны в `REPORT.md`.
- [ ] Демонстрационный сценарий (студент → преподаватель → отчёт) работает.
- [ ] `README.md`, `AI_USAGE.md`, `REPORT.md` заполнены; углубление не заявлено.
- [ ] Коммит `stage-a` и итоговый коммит/тег `lab4` есть.
- [ ] На защите 준비но: сквозной сценарий, crash и восстановление, ручное решение преподавателя, локальное изменение требования с тестом.

---

**Примечание агента:** план написан под траекторию Python Core по умолчанию. Если на DG-0/DG-2 выбрана другая траектория (Backend: FastAPI + PostgreSQL + SQLAlchemy), переписать шаги 7.1–7.2 (HTTP маршруты вместо CLI) и 7.6 (Dockerfile + Compose вместо wheel), оставив Фазы 0, 1, 5 и структуру тестов без изменений.