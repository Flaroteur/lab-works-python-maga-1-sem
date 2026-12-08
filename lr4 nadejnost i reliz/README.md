# ЛР 4. Надёжность интеллектуального сервиса и релиз

Траектория: Python Core; Уровень: основной.

Углубление (совместимость plugin API между версиями, миграция данных, durable очередь, outbox, canary-оценка) не выполняется. Рантайм-зависимости — только stdlib; pytest используется как dev-зависимость.

Документ фиксирует контракт и допущения до написания кода (Фаза 1) и содержит заполненные разделы установки, CLI, plugin API, backup/restore и ограничений.

## Переиспользование ЛР 1–3

| Что берём | Откуда | Как используется в ЛР 4 |
|---|---|---|
| `Submission`, `AnalysisReport`, `AnalysisContext`, `Evidence`, `Assignment`, `AiDeclaration` | `lab1_intake.models` | Неизменяемые доменные модели; новые модели ЛР 4 ссылаются на них, не дублируют поля. `Evidence` сохраняет 1-based нумерацию строк исходного `text`/`code`. |
| `IntakeError` (`FormatError`, `SchemaError`, `ConflictError`, `AnalyzerError`) | `lab1_intake.errors` | Источник permanently невалидных данных; `PermanentError` классифицирует их как неповторяемые. |
| `hash_submission` | `lab1_intake.hashing` | Стабильный хеш сдачи для `idempotency_key` и для связи попытки со сдачей. |
| `REGISTRY`, `register`, `create` | `lab1_intake.registry` | Единый реестр фабрик анализаторов; новый плагин подключается через него, без `if analyzer_id == ...` в центральном сервисе. |
| `ThreadPoolExecutor` (через `lab3_executor.adapter.SyncAnalyzerAdapter`) | stdlib `concurrent.futures`, обёртка ЛР 3 | Конкурентный конвейер; ЛР 4 добавляет сбор ошибок плагинов (collect-errors), не меняя адаптер. |
| `AnalysisJob`, `JobStatus`, `JobResult`, `ExecutorError` | `lab3_executor.models`, `lab3_executor.errors` | Состояние задания и контракт `analyze`; `JobAttempt` ЛР 4 хранит историю попыток, не заменяя `AnalysisJob`. |
| `JobRepository`, `InMemoryJobRepository`, `SqliteJobRepository` | `lab3_executor.repository*`, `lab3_executor.repository_sqlite` | Базовый контракт и SQLite-журнал; `JobRepositoryExtended` ЛР 4 расширяет интерфейс, а не переписывает базовый. |
| `check_idempotency` | `lab3_executor.idempotency` | Проверка повторной записи результата до сохранения канонического отчёта. |

Синхронный контракт ЛР 1–3 сохраняется: `analyze(submission, context) -> AnalysisReport`. Доменный слой не читает stdin, не делает HTTP и не знает про HTTP-статусы; единственный «край» — `cli.py`.

## Контракт и допущения

Зафиксированные решения DG-3…DG-10:

- **DG-3.** `TeacherDecision` создаётся только CLI/преподавателем. Анализатор не имеет права формировать решение и не выставляет `outcome` автоматически.
- **DG-4.** Для одного job не более одного канонического итогового отчёта. Отдельные попытки и их диагностические результаты хранятся в таблице `attempts`; флаг `canonical_report_written` защищает от дубля.
- **DG-5.** Два разных `TeacherDecision` на один `report_id` сохраняются как история: в таблице `teacher_decisions` нет `UNIQUE(report_id)`.
- **DG-6.** `PermanentError(retryable=False)`, `TransientError(retryable=True)`, `RecoveryError` — доменные исключения с полями `code` и `message`. Permanent-ошибка не повторяется; transient-ошибка повторяется до `max_attempts`.
- **DG-7.** `retry_call` + экспоненциальный backoff + jitter через `random.Random(seed)` (детерминированно для тестов). Тайм-аут не отменяет внешнюю операцию, поэтому повторная запись результата идемпотентна.
- **DG-8.** `crash_after_compute` (после вычисления, до сохранения) и `crash_after_save` (после сохранения, до подтверждения статуса `succeeded`); после перезапуска `recover_unfinished` обнаруживает незавершённую попытку и применяет политику восстановления. История не перезаписывается.
- **DG-9.** `struct_log` пишет JSON с полями `correlation_id`, `job_id`, `attempt_no`, `status`, `duration_ms`, `error_code`, `analyzer_version`. В логи не попадают `submission.text`, `submission.code`, токены и секреты.
- **DG-10.** `PluginProtocol.analyze(Submission, AnalysisContext) -> AnalysisReport`; `FailingPlugin` для тестов бросает `TransientError`/`PermanentError`. Ошибка одного плагина собирается (collect-errors) и не ломает обработку остальных сдач.

### Явные определения

- **`correlation_id`** — сквозной идентификатор одной обрабатываемой сдачи (от приёма до отчёта), связывающий все структурированные логи и попытки; не равен `job_id` и не меняется при повторах.
- **`max_attempts`** — максимальное число попыток для transient-ошибок одного задания; permanent-ошибка прерывается после первой попытки.
- **Канонический отчёт** — единственный итоговый `AnalysisReport` для задания, который видит студент; диагностические результаты неудачных/прерванных попыток хранятся отдельно и каноническими не считаются.
- **`TeacherDecision`** — решение человека (`decision_id`, `report_id`, `teacher_id`, `outcome`, `rationale`, `created_at`) с `outcome` из `{no_issue, needs_clarification, policy_violation}`; при `policy_violation` `rationale` обязателен.

## Установка

### Установка из исходников (режим разработки)

```powershell
python -m pip install -e ".[dev]"
```

### Сборка wheel и установка в чистое окружение (релиз)

```powershell
python -m build --wheel
# → dist\lab1_intake-0.1.0-py3-none-any.whl (69 183 байт; содержит lab4_release 0.4.0)

python -m venv --clear .venv-clean
.\.venv-clean\Scripts\python -m pip install dist\lab1_intake-0.1.0-py3-none-any.whl
# → Successfully installed lab1-intake-0.1.0
```

Имя дистрибутива — `lab1_intake-0.1.0` (одна корневая сборка `lab1-intake` с четырьмя пакетами под `src/`, см. DG-2 плана), а не `lab4_release-0.4.0`.

**Обход проблемы с TLS:** в этой среде `pip install build` может падать с
`Could not find a suitable TLS CA certificate bundle, invalid path: C:\Program Files\PostgreSQL\16\ssl\certs\ca-bundle.crt`
из-за переменной окружения `CURL_CA_BUNDLE`. Перед pip-командами выполните:

```powershell
Remove-Item Env:CURL_CA_BUNDLE
```

Переменная не хранится в репозитории.

Проверка: из каталога ВНЕ репозитория `python -c "import lab4_release; print(lab4_release.__version__)"` → `0.4.0`; версии при импорте: `0.1.0 0.2.0 0.3.0 0.4.0`.

## CLI

Все команды запускаются из корня репозитория:

```powershell
python -m lab4_release cli <подкоманда> [аргументы]
```

Токен `cli` опционален (`main` отбрасывает ведущий `cli`). Путь к БД по умолчанию: `.lab4_release.db` (флаг `--db`).

| Подкоманда | Флаги | Назначение |
|---|---|---|
| `submit` | `path`, `--analyzer-id`, `--config-hash`, `--idempotency-key`, `--db` | поставить сдачи из JSONL в очередь (статус `pending`) |
| `analyze` | `path`, `--analyzer-id`, `--db` | проанализировать сдачи и сохранить отчёты |
| `status` | `job_id`, `--db` | вывести статус задания по `job_id` |
| `report` | `job_id`, `--db` | вывести отчёт задания или ошибку `not_found` |
| `teacher-decision` | `--report-id`, `--teacher-id`, `--outcome` (`no_issue` | `needs_clarification` | `policy_violation`), `--rationale`, `--db` | сохранить решение преподавателя по отчёту |
| `backup` | `--backup-path`, `--db` | скопировать файл SQLite-хранилища |
| `restore` | `--backup-path`, `--db` | восстановить файл из копии с `PRAGMA integrity_check` |
| `resume` | `--policy` (`retry` | `fail`), `--db` | восстановить незавершённые попытки по политике |

Примеры команд и JSON-вывода (реальный прогон):

```powershell
python -m lab4_release cli submit tests\fixtures\valid.jsonl --db <tmp> --analyzer-id length --config-hash cfg --idempotency-key demo
# → {"jobs": [{"job_id": "s1", "status": "pending"}, {"job_id": "s1", "status": "pending"}, {"job_id": "s2", "status": "pending"}]}

python -m lab4_release cli analyze tests\fixtures\valid.jsonl --db <tmp> --analyzer-id length
# stderr: JSON-логи attempt_started / attempt_finished с полями
# correlation_id, job_id, attempt_no, status, duration_ms, error_code, analyzer_version
# stdout: {"by_status": {"succeeded": 3}, "total_retries": 1}

python -m lab4_release cli report s1 --db <tmp>
# → {"analyzer_id": "length", "analyzer_version": "1.0.0", ...} (score null, evidence с 1-based строками)

python -m lab4_release cli teacher-decision --report-id r-1 --teacher-id t-1 --outcome no_issue --rationale ok --db <tmp>
# → JSON решения (decision_id, report_id, teacher_id, outcome, rationale, created_at)

python -m lab4_release cli backup --backup-path release.bak.db --db <tmp>
# → {"backup": "release.bak.db"}
python -m lab4_release cli restore --backup-path release.bak.db --db <tmp>
# → {"restore": "<tmp>"}

python -m lab4_release cli status nope --db <tmp>
# → exit 1, stderr: {"code": "not_found", "message": ...}; traceback не печатается
python -m lab4_release cli teacher-decision --report-id s1 --teacher-id t-1 --outcome policy_violation --db <tmp>
# → exit 1, JSON-ошибка: rationale обязателен при policy_violation
```

Ошибки выводятся как JSON с полями `code`/`message` в stderr, без traceback; несуществующая команда → exit 1.

## Plugin API

Контракт плагина (DG-10):

```python
from typing import runtime_checkable, Protocol
from lab1_intake.models import Submission, AnalysisContext, AnalysisReport

@runtime_checkable
class PluginProtocol(Protocol):
    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport: ...
```

Регистрация анализатора идёт через реестр ЛР 1 (без `if analyzer_id == ...` в сервисе):

```python
from lab1_intake.registry import register

class MyPlugin:
    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport:
        # анализ без eval/exec; возвращает AnalysisReport
        return AnalysisReport(...)

register("my-id", lambda: MyPlugin())
```

Обработка нескольких сдач с изоляцией ошибок — `analyze_all(submissions, context, plugin)` из `lab4_release.plugins`: возвращает `(reports: list[AnalysisReport], errors: list[Exception])`; исключение одного плагина не прерывает обработку остальных сдач. Тестовый `FailingPlugin(fail_on=..., error=...)` бросает `PermanentError`/`TransientError` на заданных сдачах и валидный отчёт — на остальных.

## Backup/restore

Из `lab4_release.backup_restore` (только stdlib):

- `backup(db_path, backup_path)` — копирует файл SQLite (`shutil.copy2`), создаёт родительские каталоги `backup_path`, поднимает `FileNotFoundError`, если источника нет.
- `restore(backup_path, db_path)` — перед копированием проверяет копию через `PRAGMA integrity_check`; при неудаче поднимает `RecoveryError(code="integrity_check_failed")` и не перезаписывает целевой файл.
- `check_integrity(db_path)` — возвращает `True`, если `PRAGMA integrity_check` = `ok`.

CLI:

```powershell
python -m lab4_release cli backup --backup-path <путь-копии> --db <путь-БД>
python -m lab4_release cli restore --backup-path <путь-копии> --db <путь-БД>
```

## Допущения и ограничения

- Все фикстуры и замеры — синтетические; реальные работы студентов, токены, пароли и секреты в репозитории не хранятся; в сдачах код не исполняется (безопасного исполнения кода нет).
- Локальный SQLite-процесс, один экземпляр CLI, модель доступа — локальный файловой системы; не называть учебный прототип production-системой без проверки свойств надёжности.
- Выводы анализатора ограничены рубрикой и `evidence` (1-based строки исходного `text`/`code`); `score` ≠ вердикт о плагиате/ИИ-авторстве.
- Углубление не выполнено: совместимость plugin API между версиями, миграция данных, durable очередь, outbox, canary-оценка не делались.
- Результаты измерений, сценарии отказов и протокол воспроизводимости — в `REPORT.md`.
