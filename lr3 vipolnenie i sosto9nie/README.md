# ЛР 3 «Конкурентная обработка и состояние системы» — пакет `lab3_executor`

Пакет `src/lab3_executor/` версии `0.3.0` реализует конкурентное выполнение анализа сдач с хранением состояния в SQLite: постановка задач в очередь с лимитом параллельности (`concurrency_limit`) и лимитом очереди (`queue_limit`), тайм-ауты, отмена, идемпотентная постановка через `idempotency_key`, атомарная запись результата и отчёта в одной транзакции, CLI (`submit`, `analyze`, `status`, `report`) и измерения wall time / throughput.

Траектория: **Python Core**; Уровень: **основной**. Только stdlib + pytest (dev). Углубление не выполнялось.

## Установка и запуск

```powershell
# Установка пакета (из корня репозитория)
python -m pip install .

# При ошибке TLS / CA-сертификатов (build-зависимости не скачиваются):
python -m pip install . --no-build-isolation

# Прогон тестов
python -m pytest -q

# Проверка компиляции всего src
python -m compileall -q src

# CLI: подкоманды submit / analyze / status / report
python -m lab3_executor.cli submit --help
python -m lab3_executor.cli status --help
python -m lab3_executor.cli report --help
```

## Переиспользование ЛР 1–2

Из готовых ЛР 1 и ЛР 2 переиспользуются через обычный импорт пакетов под одним проектом `lab1-intake` (`src/`):

| Откуда | Что берётся | Зачем в ЛР 3 |
|--------|-------------|--------------|
| `src/lab1_intake/models.py` | Модели `Submission`, `Assignment`, `AnalysisReport`, `Evidence`, `AnalysisContext` | Входные сдачи и отчёты анализатора jobs |
| `src/lab1_intake/hashing.py` | Функция `hash_submission(submission) -> str` | `submission_hash` для идемпотентности (DG-4) |
| `src/lab1_intake/errors.py` | Класс `IntakeError` с атрибутами `code` / `message` | Доменные ошибки приёма (основа стиля ошибок ЛР 3) |
| `src/lab1_intake/registry.py` | `REGISTRY`, `register(analyzer_id, factory)`, `create(analyzer_id)` | Получение экземпляра анализатора по `analyzer_id` |
| `src/lab1_intake/service.py` | Синхронный метод `IntakeService.analyze(...)` | Обёртывается адаптером в `lab3_executor/adapter.py` и выполняется в пуле потоков |

ЛР 2 (`src/lab2_similarity/`) подключается как другой анализатор через тот же `REGISTRY`/`create` — без изменений в коде ЛР 2.

## Контракт и допущения

Все решения ниже зафиксированы пользователем на décision-гейтах DG-3 … DG-11 и обязательны к реализации.

### DG-3 — Модели задач

- `JobStatus` — `enum` со значениями `pending`, `running`, `succeeded`, `failed`, `cancelled`, `timeout`.
- Переходы статуса только `pending → running → терминальный` (`succeeded` / `failed` / `cancelled` / `timeout`); обратных переходов нет.
- `AnalysisJob` — `frozen` dataclass с полями:
  `job_id`, `submission_id`, `submission_hash`, `analyzer_id`, `config_hash`, `status`, `attempt_no`, `created_at`, `started_at`, `finished_at`, `error`.
- `JobResult` — `frozen` dataclass с полями `job_id`, `status`, `report` (`AnalysisReport | None`), `error`.

### DG-4 — Идемпотентность по хешу сдачи

- `submission_hash` вычисляется `hash_submission()` из ЛР 1 (`src/lab1_intake/hashing.py`).
- Используется как часть `idempotency_key`: повтор с одинаковыми `submission_hash`, `analyzer_id`, `config_hash` → тот же существующий job; с другой нагрузкой → конфликт.

### DG-5 — Политика ошибок: collect-errors

- Один провал job не отменяет остальные результаты. Ошибки собираются по job, выполнение_batch не прерывается.

### DG-6 — Коды ошибок и доменные исключения

Коды ошибок (`ExecutorError` и подклассы с атрибутами `code` и `message`):

| code | Когда возникает |
|------|-----------------|
| `queue_full` | Очередь переполнена при постановке job |
| `timeout` | Job превысил установленный тайм-аут |
| `cancelled` | Job отменён пользователем (`cancel`) |
| `adapter_error` | Адаптер анализатора бросил исключение |
| `not_found` | Job или отчёт не найдены |
| `idempotency_conflict` | Тот же `idempotency_key`, но другие `submission_hash` / `analyzer_id` / `config_hash` |

CLI показывает ошибки как JSON, не выводит traceback.

### DG-7 — Контракт исполнителя (`Executor`)

- `submit(submission, analyzer_id, config_hash, idempotency_key) -> AnalysisJob` — постановка в очередь.
- `execute() -> list[JobResult]` — выполнение всех поставленных job с соблюдением лимитов.
- `cancel(job_id) -> bool` — отмена до старта или во время выполнения.
- `status(job_id) -> JobStatus | None` — получение текущего статуса.
- `report(job_id) -> JobResult | None` — получение результата job.

### DG-8 — Лимиты параллельности и очереди

- `concurrency_limit` — семафор на количество одновременно выполняющихся job.
- `queue_limit` — размер очереди поставленных job.
- Превышение `queue_limit` при постановке → `ExecutorError(code="queue_full")`; сдача сохраняется, остальные job не отменяются.

### DG-9 — Тайм-аут и отмена

- Каждый job имеет тайм-аут.
- Отмена через `future.cancel()`.
- `CancelledError` перехватывается и переводит job в статус `cancelled`; не проглатывается.

### DG-10 — Хранение и идемпотентность

- `JobRepository` — интерфейс с методами `add`, `get`, `update_status`, `save_report`, `list_all`.
- Реализации: `InMemoryJobRepository` (в памяти, `threading.Lock`) и `SqliteJobRepository` (SQLite, таблицы `jobs` и `reports`).
- `idempotency_key` проверяется перед созданием job: тот же ключ с одинаковыми полями → существующий job; с другой нагрузкой → `ExecutorError(code="idempotency_conflict")`.
- Атомарная запись: переход в `succeeded` + сохранение отчёта в одной транзакции SQLite; при ошибке сохранения — rollback.

### DG-11 — Проект, пакет, зависимости

- Один проект `lab1-intake` (корневой `pyproject.toml` с `where=["src"]` подхватывает все пакеты автоматически; `pyproject.toml` не меняется).
- Пакет `lab3_executor` версии `0.3.0` под `src/lab3_executor/`.
- Dev-зависимость: `pytest>=8`. Новых рантайм-зависимостей не добавляется (только stdlib).

## Модель конкурентности

- Python Core, `concurrent.futures.ThreadPoolExecutor` (потоки) по умолчанию.
- Обоснование выбора потоков (а не процессов) для CPU-анализа даётся в измерениях (Фаза 5 плана, `REPORT.md`).
- Синхронный `IntakeService.analyze` из ЛР 1 оборачивается в адаптер (`lab3_executor.adapter`) и вызывается в пуле потоков — CPU-анализ не блокирует основной поток тестов.
- Исполнитель закрывается при выходе из контекстного менеджера (`__enter__` / `__exit__`).

## Команды проверки

Все команды запускаются из корня репозитория (пути с пробелами в кавычках):

```powershell
python --version                        # >= 3.11
python -m pytest -q
python -m compileall -q src
python -m pip install -e .

# Чистый venv
python -m venv .venv-clean
.\.venv-clean\Scripts\python -m pip install .
.\.venv-clean\Scripts\python -c "import lab3_executor; print(lab3_executor.__version__)"  # 0.3.0

# CLI: submit / analyze / status / report (точка входа — ``python -m lab3_executor <подкоманда>``)
# submit и analyze выполняются в рамках одного экземпляра ``Executor`` (одна сессия);
# status / report читают состояние из ``--db`` и видны в новом процессе.
python -m lab3_executor submit submissions.jsonl --db .lab3_jobs.db --analyzer-id length --config-hash cfg-v1 --idempotency-key demo-1 --concurrency-limit 3 --queue-limit 10 --timeout 5.0
# -> {"jobs": [{"job_id": "...", "status": "pending"}]}
python -m lab3_executor analyze --db .lab3_jobs.db --concurrency-limit 3 --queue-limit 10 --timeout 5.0
python -m lab3_executor status <job_id> --db .lab3_jobs.db
python -m lab3_executor report <job_id> --db .lab3_jobs.db
# -> {"job_id": "...", "status": "succeeded"}   или   {"code": "not_found", "message": "..."}
python -m lab3_executor measure --analyzer-id length --jobs 20 --concurrency-limit 3
```

## Примеры импорта (CLI submit → JSON)

Успешная постановка (статус ``pending``):
```powershell
python -m lab3_executor submit submissions.jsonl --db .lab3_jobs.db --analyzer-id length --config-hash cfg-v1 --idempotency-key key-1
# -> {"jobs": [{"job_id": "...", "status": "pending"}]}
```

Повтор с тем же ``idempotency-key`` и той же нагрузкой → тот же job (идемпотентность):
```powershell
# -> тот же job_id, дубль не создаётся
```

Конфликт идемпотентности — тот же ключ, но другая нагрузка (другой ``submission_hash``/``analyzer_id``/``config_hash``):
```powershell
python -m lab3_executor submit other.jsonl --db .lab3_jobs.db --analyzer-id length --config-hash cfg-v2 --idempotency-key key-1
# -> {"code": "idempotency_conflict", "message": "ключ идемпотентности 'key-1' с другой нагрузкой"}
```

Превышение ``queue_limit`` при постановке:
```powershell
# -> {"code": "queue_full", "message": "очередь переполнена"}
```

CLI выводит ошибки как JSON (поля ``code``/``message``), без traceback.

## Измерения (wall time / throughput / число ошибок)

Замеры для последовательного и конкурентного режима на одном наборе из 20 синтетических заданий (конкурентный режим: ``concurrency_limit=3``) снимаются скриптом ``src/lab3_executor/measure.py`` и публикуются в ``REPORT.md`` (§ «Измерения»).

Измерено на текущем железе с анализаторами ЛР 1 (``length``, ``template``):
- 20 заданий, ``concurrency_limit=3``, ``queue_limit=100``, тайм-аут 10 с.
- Последовательно (``concurrency_limit=1``): wall time ≈ 0.008 с, throughput ≈ 2400–2500 зад./с, ошибок 0.
- Конкурентно (``concurrency_limit=3``): wall time ≈ 0.008 с, throughput ≈ 2500–2600 зад./с, ошибок 0.
- speedup ≈ 1.00–1.08 (задачи — микро-операции; накладные расходы пула потоков перекрывают выгоду параллелизма — ожидаемый результат, см. риск в PLAN-LR3.md §12).

Точные числа зависят от анализатора и железа; см. ``REPORT.md`` и вывод ``python -m lab3_executor measure ...``.

## Известные ограничения

- Углубление не выполнялось: входные точки, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы, дескрипторы не используются.
- Восстановление прерванной CLI-обработки и конкурентная запись SQLite с повторами — не сделаны (отнесены к углублению).
- Корпус сдач синтетический, без реальных данных студентов; тестовые фикстуры только синтетические.
- `score` / `similarity` ≠ вердикт о плагиате — любое высокое сходство требует ручной проверки.

## Связанные документы

- `PLAN-LR3.md` — атомарный план выполнения лабораторной (DG-гейты, шаги, матрица проверок).
- `ЛР_3_Выполнение_и_состояние.md` / `.pdf` — исходное задание (источник истины, не править).
- `src/lab1_intake/` — готовая ЛР 1 (база переиспользования).
- `src/lab2_similarity/` — готовая ЛР 2 (анализатор сходства, подключается через реестр).
- `AI_USAGE.md` — где использовался ИИ, что проверено вручную.
- `REPORT.md` — траектория, уровень, измерения wall time / throughput, известные ограничения, отметки сценариев проверки.
