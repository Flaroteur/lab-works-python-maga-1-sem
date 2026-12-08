# ЛР 4. Надёжность интеллектуального сервиса и релиз

Траектория: Python Core; Уровень: основной.

Углубление (совместимость plugin API между версиями, миграция данных, durable очередь, outbox, canary-оценка) не выполняется. Рантайм-зависимости — только stdlib; pytest используется как dev-зависимость.

Документ фиксирует контракт и допущения до написания кода (Фаза 1) и содержит заготовки разделов, которые будут заполнены на Фазах 3–5.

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

Заполняется на шаге 7.6 (сборка wheel и установка в `.venv-clean`). Предварительно: `python -m pip install -e ".[dev]"`.

## CLI

Заполняется после шага 7.2. Планируемые подкоманды: `submit`, `analyze`, `status`, `report`, `teacher-decision`, `backup`, `restore`, `resume`.

## Plugin API

Заполняется после шага 6.7. Контракт: `analyze(Submission, AnalysisContext) -> AnalysisReport`; плагин регистрируется через `REGISTRY`/`register`, ошибающийся плагин изолирован collect-errors.

## Backup/restore

Заполняется после шага 7.3. Планируемые операции: `backup(db_path, backup_path)` и `restore(backup_path, db_path)` с проверкой целостности SQLite после восстановления.

## Допущения и ограничения

- Все фикстуры синтетические; реальные работы студентов, токены и секреты в репозитории не хранятся.
- Учебный прототип: безопасного исполнения кода нет, выводы анализатора ограничены рубрикой и основами (evidence), масштаб — локальный процесс с SQLite; не называть production-системой без проверки свойств надёжности.
- Результаты измерений, сценарии отказов и протокол воспроизводимости будут добавлены в `REPORT.md` по мере выполнения Фаз 3–5.
