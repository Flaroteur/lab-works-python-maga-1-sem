# План выполнения ЛР 3 — «Конкурентная обработка и состояние системы»

**Формат:** атомарные шаги для ИИ-агента. Каждый шаг: `цель → вход (что прочитать) → решение → действие → проверка → артефакт`.
**Область:** этап А + этап Б, **основной уровень**, траектория **Python Core** по умолчанию. Углубление не трогаем без явного запроса.
**Источник задания:** `ЛР_3_Выполнение_и_состояние.md` (и PDF) в этой же папке.
**База:** готовая ЛР 1 (`src/lab1_intake/`) и ЛР 2 (`src/lab2_similarity/`), теги `lab1`, `lab2`.

---

## 0. Правила работы агента

1. Выполнять шаги строго по порядку. Не переходить к шагу `N+1`, пока не пройдена проверка шага `N`.
2. Перед каждым маркером **DG (decision gate)** остановиться и спросить пользователя. Не принимать решение молча.
3. Ни один шаг не должен создавать файлы вне папки `lr3 vipolnenie i sosto9nie/` и `src/`, если это явно не разрешено пользователем.
4. Не запускать код из сдач. Не читать `.env`, ключи, реальные работы студентов. Тестовые фикстуры — только синтетические.
5. Не добавлять зависимости «на всякий случай». Для траектории Core — только stdlib + pytest (dev).
6. Результат каждого шага — реальный файл или реально прошедшая команда. «Сделано мысленно» не считается.
7. Сохранять исходные данные неизменными: никаких `strip()`/мутаций по месту на входных объектах.
8. В конце каждой фазы показывать пользователю краткий отчёт: что сделано, что проверено, что осталось.

---

## 1. Жёсткие ограничения из задания (держать в голове)

| Ограничение | Где в задании | Как соблюдать |
|---|---|---|
| `AnalysisJob` с полями: `job_id`, `submission_id`, `submission_hash`, `analyzer_id`, `config_hash`, `status`, `attempt_no`, timestamps | Этап А | dataclass-модель, frozen |
| Постановка и выполнение разделены | Этап А | `submit()` и `run()` / `execute()` — разные методы |
| `concurrency_limit` и `queue_limit`; переполненная очередь — явный отказ, сдача сохраняется | Этап А | семафор + ограниченная очередь, ошибка при переполнении |
| Каждый job имеет тайм-аут; отмена до старта и во время выполнения; `CancelledError` не проглатывается | Этап А | `future.cancel()`, `timeout`, обработка отмены |
| Синхронный `analyze` из ЛР 1 адаптирован к модели исполнения; CPU-анализ не блокирует event loop; executor закрывается при выходе | Этап А, Python Core | `concurrent.futures.ThreadPoolExecutor`/`ProcessPoolExecutor` в контекстном менеджере |
| Тестовый адаптер подтверждает соблюдение лимита; тайм-аут и отмена → правильный статус | Приёмка этапа А | управляемые фикстуры-адаптеры, события вместо случайных `sleep` |
| Один провал не теряет остальные результаты; политика fail-fast или collect-errors документирована | Приёмка этапа А | сбор ошибок по job, не прерывание всего批量 |
| Сохранить `Submission`, `AnalysisJob`, `AnalysisReport`; запись succeeded + отчёт атомарная | Этап Б | SQLite транзакция |
| После перезапуска система видит историю и обрабатывает незавершённые попытки | Этап Б | чтение из SQLite, восстановление статуса |
| `idempotency_key`: повтор с одинаковыми `submission_hash`, `analyzer_id`, `config_hash` → тот же job; с другой нагрузкой → conflict; после `failed` — новый ключ и новая попытка | Этап Б | проверка ключа перед созданием job |
| CLI: `submit`, `analyze`, `status`, `report`; новый процесс видит результаты предыдущего | Этап Б, Python Core | `argparse` + подкомкоманды, чтение из SQLite |
| rollback при ошибке сохранения; контрактные тесты in-memory и SQLite реализаций | Этап Б, Python Core | транзакции + откат, два бэкенда репозитория |
| 20 заданий с лимитом 3, переполненная очередь, отмена, тайм-аут, ошибка адаптера | Обязательные проверки | детерминированные тесты через события/барьеры, не случайные `sleep` |
| Измерения: wall time, throughput, число ошибок для последовательного и конкурентного режима | Обязательные проверки | скрипт замеров, модель нагрузки |

---

## 2. Что должно получиться (целевое дерево)

```
<корень репозитория>/
├── pyproject.toml            # проект lab1-intake, где=["src"], dev=[pytest]
├── .gitignore                # __pycache__, .venv*, .pytest_cache, dist, *.egg-info, *.db
├── src/
│   ├── lab1_intake/          # ЛР 1 (уже есть)
│   ├── lab2_similarity/      # ЛР 2 (уже будет)
│   └── lab3_executor/        # DG-0: имя пакета, версия 0.3.0
│       ├── __init__.py       # __version__ = "0.3.0", реэкспорт публичных имён
│       ├── models.py         # AnalysisJob, JobStatus, JobResult
│       ├── errors.py         # ExecutorError и подклассы (queue_full, timeout, cancelled, adapter_error)
│       ├── queue.py          # ограниченная очередь, concurrency_limit, queue_limit
│       ├── executor.py       # исполнитель: submit, run, cancel, shutdown, контекстный менеджер
│       ├── adapter.py        # обёртка над sync analyze из ЛР 1/2, тестовый медленный адаптер
│       ├── repository.py     # абстрактный репозиторий job (интерфейс)
│       ├── repository_sqlite.py  # реализация на SQLite (строка Б)
│       ├── repository_memory.py  # реализация in-memory (для контрактов)
│       ├── idempotency.py    # idempotency_key, проверка дублей и конфликтов
│       ├── cli.py            # submit, analyze, status, report
│       └── measure.py        # замеры wall time / throughput / ошибок
└── tests/
    ├── conftest.py           # фикстуры: job, медленный адаптер, события, временная БД
    ├── test_models.py
    ├── test_queue.py
    ├── test_executor.py
    ├── test_adapter.py
    ├── test_repository_memory.py
    ├── test_repository_sqlite.py
    ├── test_idempotency.py
    ├── test_cli.py
    ├── test_contract.py      # в-memory и SQLite по одному контракту
    └── test_measure.py       # измерения (может быть не на каждый запуск)

lr3 vipolnenie i sosto9nie/
├── README.md                 # установка, запуск, допущения, модель конкурентности
├── AI_USAGE.md               # где использовался ИИ, что проверено вручную
└── REPORT.md                 # траектория, уровень, измерения, ограничения, сценарии
```

**DG-0.** Подтвердить имя пакета `lab3_executor` и траекторию. По умолчанию: **Python Core** (concurrent.futures + SQLite + CLI). Решите: использовать ли `threading` или `multiprocessing` для CPU-анализа (по умолчанию — потоки, объяснение в измерениях).

---

## 3. Фаза 0 — Разведка (без написания кода)

**Цель:** убрать неопределённость до первого коммита.

### 3.1 Прочитать исходники задания
- **Вход:** `ЛР_3_Выполнение_и_состояние.md` целиком; при расхождениях — PDF.
- **Действие:** выписать все проверяемые требования из §§ «Приёмка этапа А», «Обязательные проверки», «Итоговый результат и защита».
- **Проверка:** список содержит: AnalysisJob модели, разделение постановки/выполнения, concurrency_limit, queue_limit, отказ при переполнении, тайм-аут, отмена до старта и во время выполнения, CancelledError не проглатывается, адаптер sync→executor, CLI submit/analyze/status/report, SQLite, idempotency_key, атомарная запись, чтение после перезапуска, rollback, измерения wall time/throughput.
- **Артефакт:** none (наблюдение, позже в `REPORT.md`).

### 3.2 Проверить артефакты ЛР 1 и ЛР 2
- **Вход:** `src/lab1_intake/`, `src/lab2_similarity/` (если уже созданы).
- **Действие:** определить, какие части переиспользуются (модели `Submission`, `AnalysisReport`, `Evidence`, `IntakeService`, `Registry`, `JsonlSource`).
- **Проверка:** список пригодного кода фиксируется в `README.md` разделом «Переиспользование ЛР 1–2».
- **Артефакт:** запись в README.

### 3.3 DG-1 — отсутствующих данных нет, но нужны фикстуры
- **Вопрос пользователю:** «Файлов для ЛР 3 нет (не требуются). Все фикстуры — синтетические. Подтвердить использование только stdlib + pytest?»
- **Проверка:** пользователь подтвердил.
- **Артефакт:** none.

### 3.4 DG-2 — пакет, траектория, модель конкурентности
- **DG-2a:** подтвердить `lab3_executor` и Core по умолчанию.
- **DG-2b:** потоки или процессы для CPU-анализа? По умолчанию — `ThreadPoolExecutor` (анализ в ЛР 1–2 не тяжёлый CPU, потоки достаточно). Обоснование — в измерениях (Фаза 5).
- **Проверка:** траектория зафиксирована в `REPORT.md` строкой `Траектория: Python Core; Уровень: основной`.

### 3.5 Проверить окружение
- **Команды:**
  - `python --version` (3.11+)
  - `git status --short` (чистое/понимание изменений)
  - `python -m pytest --version`
- **Проверка:** версия Python ≥3.11; git-репозиторий есть.
- **Артефакт:** none.

---

## 4. Фаза 1 — Фиксация контракта (решения до кода)

**Цель:** чтобы агент не переписывал модель после написания тестов. Каждое решение — строка в README.

### 4.1 Модели (DG-3)
| Модель | Поля | Правило |
|---|---|---|
| `JobStatus` enum | `pending`, `running`, `succeeded`, `failed`, `cancelled`, `timeout` | только эти переходы |
| `AnalysisJob` | `job_id`, `submission_id`, `submission_hash`, `analyzer_id`, `config_hash`, `status`, `attempt_no`, `created_at`, `started_at`, `finished_at`, `error` | frozen dataclass |
| `JobResult` | `job_id`, `status`, `report` (AnalysisReport|None), `error` | frozen dataclass |

- **Решение DG-3:** `status` переходит `pending → running → succeeded/failed/cancelled/timeout`; обратных переходов нет.
- **Решение DG-4:** `submission_hash` — хеш из ЛР 1 (`hashing.py`), используется для idempotency.
- **Решение DG-5:** политика ошибок — `collect-errors` (один провал не отменяет остальные), документируется в README.
- **Проверка:** решения записаны; пользователь не возражает.

### 4.2 Коды ошибок
| code | когда |
|---|---|
| `queue_full` | очередь переполнена при постановке |
| `timeout` | job превысил тайм-аут |
| `cancelled` | job отменён пользователем |
| `adapter_error` | адаптер анализатора бросил исключение |
| `not_found` | job/report не найдены |
| `idempotency_conflict` | тот же ключ, другая нагрузка |

- **Решение DG-6:** ошибки — доменные исключения с атрибутами `code`, `message`; CLI показывает JSON, не traceback.
- **Проверка:** зафиксировано в README.

### 4.3 Контракт исполнителя (DG-7)
- `submit(submission, analyzer_id, config_hash, idempotency_key) -> AnalysisJob` — постановка в очередь.
- `execute() -> list[JobResult]` — выполнение всех поставленных job с соблюдением лимитов.
- `cancel(job_id) -> bool` — отмена до старта или во время выполнения.
- `status(job_id) -> JobStatus|None` — получение статуса.
- `report(job_id) -> JobResult|None` — получение результата.
- **Решение DG-8:** `concurrency_limit` — семафор на同時ное выполнение; `queue_limit` — размер очереди; превышение → `ExecutorError(code="queue_full")`.
- **Решение DG-9:** тайм-аут на каждый job; отмена через `future.cancel()`; `CancelledError` перехватывается и переводит job в статус `cancelled`, не проглатывается.
- **Проверка:** контракт зафиксирован.

### 4.4 Хранение и idempotency (DG-10)
- Репозиторий: интерфейс `JobRepository` с методами `add(job)`, `get(job_id)`, `update_status(job_id, status, ...)`, `save_report(job_id, report)`, `list_all()`.
- Реализации: `InMemoryJobRepository` и `SqliteJobRepository`.
- `idempotency_key`: проверка перед созданием job; тот же ключ + одинаковые `submission_hash`/`analyzer_id`/`config_hash` → существующий job; с другой нагрузкой → `ExecutorError(code="idempotency_conflict")`.
- Атомарная запись: `succeeded` + отчёт в одной транзакции SQLite.
- **Проверка:** контракт зафиксирован.

### 4.5 Итог фазы
- **Артефакт:** `README.md` с разделами «Контракт и допущения».
- **Проверка:** агент может ответить на вопрос «что такое job_id, idempotency_key, concurrency_limit, queue_full» не заглядывая в код.

---

## 5. Фаза 2 — Каркас пакета

### 5.1 `pyproject.toml`
- **Действие:** обновить корневой `pyproject.toml` — пакет `lab3_executor` версии `0.3.0` под `src/`, dev=`["pytest>=8"]`, нет новых рантайм-зависимостей.
- **DG-11:** вопрос — общий проект `lab1-intake` с тремя пакетами под `src/`? По умолчанию: да, один проект.
- **Проверка:** `python -c "import tomllib,pathlib; ..."` — разбор конфига без установки.

### 5.2 `.gitignore`
- **Действие:** добавить `*.db`, `*.sqlite` (файлы БД SQLite).
- **Проверка:** `git status --short` не показывает мусора.

### 5.3 Пакет и пустые модули
- **Действие:** создать дерево из §2 с `__init__.py`; в `__init__.py` — `__version__ = "0.3.0"` и реэкспорт公開ых имён (`AnalysisJob`, `JobStatus`, `Executor`, `JobRepository`).
- **Проверка:** `python -c "import lab3_executor; print(lab3_executor.__version__)"` → `0.3.0`.
- **Артефакт:** каркас.

### 5.4 Тестовая инфраструктура
- **Действие:** `tests/conftest.py` с фикстурами: `job_factory()`, `slow_adapter()`, `temp_sqlite_db()`, `queue_limits(concurrency=3, queue=10)`.
- **Проверка:** `python -m pytest -q` → `no tests ran` (выход 5 допустим) либо добавить smoke-тест.
- **Артефакт:** `tests/conftest.py`.

---

## 6. Фаза 3 — Этап А: Ограниченный исполнитель

### 6.1 `models.py` — модели задач
- **Действие:** `JobStatus` enum; `AnalysisJob` frozen dataclass со всеми полями; `JobResult` frozen dataclass.
- **Проверка:** попытка изменить поле `AnalysisJob` вызывает `FrozenInstanceError`.
- **Артефакт:** `models.py`, `tests/test_models.py`.

### 6.2 `errors.py` — доменные ошибки исполнителя
- **Действие:** `ExecutorError(Exception)` с `code`, `message`; подклассы `QueueFullError`, `TimeoutError`, `CancelledError`, `AdapterError`, `NotFoundError`, `IdempotencyConflictError`.
- **Проверка:** `python -c "from lab3_executor.errors import QueueFullError; e=QueueFullError(); print(e.code)"` → `queue_full`.
- **Артефакт:** `errors.py`, `tests/test_errors.py` (или в test_executor).

### 6.3 `queue.py` — ограниченная очередь и лимиты
- **Действие:** `class BoundedJobQueue`: `concurrency_limit` (семафор), `queue_limit` (максимум поставленных job); `put(job)` → `queue_full` если переполнено; `get()` → следующий job; `task_done()`.
- **Проверка:** тест: при `queue_limit=3` 4-я поставка → ошибка `queue_full`; первые 3 принимаются.
- **Артефакт:** `queue.py`, `tests/test_queue.py`.

### 6.4 `adapter.py` — обёртка над sync analyze
- **Действие:** `class SyncAnalyzerAdapter`: принимает `analyzer` (из реестра ЛР 1/2), `analyze(submission, context)` — вызывает sync-метод в executor (потоки/процессы); `slow_adapter` для тестов — управляемая задержка через `threading.Event`, не случайный `sleep`.
- **DG-12:** выбор `ThreadPoolExecutor` vs `ProcessPoolExecutor`. По умолчанию — потоки; обоснование в измерениях (Фаза 5).
- **Проверка:** тест: адаптер вызывает sync analyze; медленный адаптер задерживается по событию, не блокирует основной поток тестов.
- **Артефакт:** `adapter.py`, `tests/test_adapter.py`.

### 6.5 `executor.py` — основной исполнитель
- **Действие:** `class Executor`: `submit(...)`, `execute()`, `cancel(job_id)`, `status(job_id)`, `report(job_id)`, `__enter__`/`__exit__` (закрытие executor). `concurrency_limit`, `queue_limit`, тайм-аут на job. Ошибки собираются (`collect-errors`), один провал не отменяет остальные.
- **Решение DG-13:** `execute()` запускает job через `executor.submit(adapter.run, ...)`, ожидает с `as_completed` + тайм-аут; отмена через `future.cancel()`.
- **Проверка:** тест: 20 заданий, лимит 3 — не более 3 одновременно; отмена переводит в `cancelled`; тайм-аут → `timeout`; ошибка адаптера → `failed`, остальные продолжаются.
- **Артефакт:** `executor.py`, `tests/test_executor.py`.

### 6.6 Тесты этапа А — приёмка
- **Действие:** тесты по обязательным проверкам: 20 заданий с лимитом 3, переполненная очередь, отмена, тайм-аут, ошибка адаптера. События/барьеры вместо случайных `sleep`.
- **Проверка:** `python -m pytest -q tests/test_queue.py tests/test_executor.py tests/test_adapter.py` → все зелёные.
- **Контрольная точка:** показать пользователю; коммит `git add -A && git commit -m "lab3-stage-a: ограниченный исполнитель"`; тег `lab3-stage-a`.
- **Проверка:** `git status --short` пуст; `git log -1 --oneline` содержит `stage-a`.
- **Артефакт:** коммит.

---

## 7. Фаза 4 — Этап Б: Хранение и интерфейс

### 7.1 `repository.py` — интерфейс репозитория
- **Действие:** абстрактный класс `JobRepository` с методами `add`, `get`, `update_status`, `save_report`, `list_all`.
- **Проверка:** импорт без ошибок.
- **Артефакт:** `repository.py`.

### 7.2 `repository_memory.py` — in-memory реализация
- **Действие:** `InMemoryJobRepository`: `dict` в памяти, защита потоками (`threading.Lock`).
- **Проверка:** тесты contract (см. 7.5) проходят для памяти.
- **Артефакт:** `repository_memory.py`.

### 7.3 `repository_sqlite.py` — SQLite реализация
- **Действие:** `SqliteJobRepository`: таблицы `jobs` и `reports`; `idempotency_key` с уникальным ограничением; атомарная запись `succeeded` + отчёт в одной транзакции; rollback при ошибке сохранения.
- **Проверка:** тест: новый процесс CLI видит результаты предыдущего (разные экземпляры `SqliteJobRepository` на одном `.db`).
- **Артефакт:** `repository_sqlite.py`, `tests/test_repository_sqlite.py`.

### 7.4 `idempotency.py` — ключ идемпотентности
- **Действие:** `check_idempotency(key, submission_hash, analyzer_id, config_hash) -> job_id|None`; conflit если тот же ключ с другими полями.
- **Проверка:** тест: повтор с теми же полями → тот же job; с другим `submission_hash` → `idempotency_conflict`.
- **Артефакт:** `idempotency.py`, `tests/test_idempotency.py`.

### 7.5 `cli.py` — CLI интерфейс
- **Действие:** `argparse` с подкомандами: `submit`, `analyze`, `status`, `report`. `submit` принимает JSONL и параметры анализатора. `analyze` запускает исполнение. `status` и `report` выводят JSON. Выход из контекстного менеджера закрывает executor.
- **Проверка:** ручной прогон: `python -m lab3_executor cli submit ...` → JSON со статусом; `status` → текущий статус; `report` → отчёт или ошибка.
- **Артефакт:** `cli.py`, `tests/test_cli.py`.

### 7.6 `measure.py` — измерения
- **Действие:** замеры wall time, throughput, число ошибок для последовательного и конкурентного режима на одном наборе (20+ заданий). Модель нагрузки описана в отчёте.
- **Проверка:** скрипт отрабатывает без ошибок; результаты записываются в `REPORT.md`.
- **Артефакт:** `measure.py`, измерения в `REPORT.md`.

### 7.7 Контрактные тесты
- **Действие:** `tests/test_contract.py`: один набор тестов для `InMemoryJobRepository` и `SqliteJobRepository` (добавление, получение, обновление статуса, сохранение отчёта, список всех, атомарность записи).
- **Проверка:** `python -m pytest -q tests/test_contract.py` — оба бэкенда зелёные.
- **Артефакт:** `test_contract.py`.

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
  - `python -m venv .venv-clean` + `.\.venv-clean\Scripts\python -m pip install .` + импорт `lab3_executor`
  - `python -m lab3_executor cli ...` — показать submit/status/report
- **Проверка:** всё зелёное; пакет импортируется в чистом venv.

### 8.2 Документы
- **Действие:** дописать `README.md` (установка, CLI, контракт, допущения, модель конкурентности, примеры), `AI_USAGE.md`, `REPORT.md` (траектория, уровень, выполненные требования, команды проверки, измерения wall time/throughput, известные ограничения).
- **Проверка:** в отчёте указано, что углубление не выполнялось; есть измерения для последовательного и конкурентного режима.

### 8.3 Подготовка к защите
- **Действие:** сценарий защиты: отменить задание во время обработки (`cancel` во время `running`); повторно открыть сохранённый отчёт после перезапуска (новый процесс CLI, тот же `.db`); объяснить переходы статуса job и границу транзакции SQLite.
- **Проверка:** демонстрация работает: `cancel` → `cancelled`; перезапуск → история видна.
- **Ограничение:** восстановление прерванной CLI-обработки и конкурентная запись SQLite с повторами — углубление, не сейчас.

### 8.4 Коммит
- **Действие:** `git add -A && git commit -m "lab3: исполнитель, хранение и CLI"`; `git tag lab3`.
- **Проверка:** `git status --short` пуст; тег есть.
- **Важно:** перед коммитом показать diff пользователю.
- **Артефакт:** коммит + тег.

---

## 9. Матрица обязательных проверок → тесты

| # | Сценарий из задания | Тест | Ожидаемый результат |
|---|---|---|---|
| 1 | 20 заданий, лимит 3 | `test_executor::test_concurrency_limit_3` | не более 3 job в `running` одновременно |
| 2 | Переполненная очередь | `test_queue::test_queue_full` | 4-я постановка → `queue_full`, сдача сохраняется |
| 3 | Отмена до старта | `test_executor::test_cancel_before_start` | статус `cancelled`, не выполняется |
| 4 | Отмена во время выполнения | `test_executor::test_cancel_during_run` | статус `cancelled`, `CancelledError` обработан |
| 5 | Тайм-аут | `test_executor::test_timeout` | статус `timeout` после превышения лимита |
| 6 | Ошибка адаптера | `test_executor::test_adapter_error` | статус `failed`, остальные job продолжаются |
| 7 | idempotency повтор (тот же job) | `test_idempotency::test_same_key_same_job` | тот же `job_id` |
| 8 | idempotency конфликт (другая нагрузка) | `test_idempotency::test_same_key_different_load` | `idempotency_conflict` |
| 9 | rollback при ошибке сохранения | `test_repository_sqlite::test_rollback_on_save_error` | статус не стал `succeeded` без отчёта |
| 10 | Чтение после перезапуска | `test_cli::test_status_after_restart` | новый процесс видит старые результаты из `.db` |
| 11 | Контракт: in-memory | `test_contract::test_memory_repository` | все операции проходят |
| 12 | Контракт: SQLite | `test_contract::test_sqlite_repository` | все операции проходят, данныеPersistent |
| 13 | Измерения wall time/throughput | `test_measure::test_measure_runs` | замеры без ошибок, результаты в отчёте |
| 14 | Evidence/результат не-null при succeeded | `test_executor::test_succeeded_has_report` | `succeeded` → `report` не None |
| 15 | Неизменность AnalysisJob | `test_models::test_job_frozen` | `FrozenInstanceError` при изменении поля |

**Проверка перед сдачей:** прогнать эти сценарии по именам и отметить в `REPORT.md` галочками.

---

## 10. Что посмотреть / почитать (по моментам времени)

| Когда | Тема | Зачем |
|---|---|---|
| Перед 5.1 | `pyproject.toml`, src-layout | три пакета под одним проектом |
| Перед 6.3 | `threading.Semaphore`, `queue.Queue` | ограниченная очередь и лимиты |
| Перед 6.4 | `concurrent.futures.ThreadPoolExecutor`, `ProcessPoolExecutor` | адаптер sync→async |
| Перед 6.5 | `concurrent.futures.as_completed`, `future.cancel()`, `CancelledError` | выполнение с лимитами и отменой |
| Перед 7.3 | `sqlite3`, транзакции, `BEGIN/COMMIT/ROLLBACK` | атомарная запись, чтение после перезапуска |
| Перед 7.5 | `argparse` подкоманды, `json.dumps` | CLI submit/analyze/status/report |
| Перед 8.1 | `time.perf_counter`, подсчёт throughput | измерения wall time и throughput |

Источник API-фактов: официальная документация Python (`concurrent.futures`, `sqlite3`, `argparse`, `threading`), не память агента. При сомнении — `python -c "import inspect; print(inspect.signature(...))"`.

---

## 11. Чего НЕ делать

- Не использовать `eval`/`exec` для адаптеров.
- Не делать очередь неограниченной (должен быть явный отказ `queue_full`).
- Не проглатывать `CancelledError` — всегда переводить job в статус `cancelled`.
- Не блокировать main поток тестов случайными `sleep` — только события/барьеры.
- Не менять оригинальную версию сдачи (Submission immutable).
- Не использовать Pydantic, SQLAlchemy, FastAPI, HTTP, ORM, PostgreSQL — это чужие траектории (Backend).
- Не реализовывать восстановление прерванной CLI-обработки и конкурентную запись SQLite с повторами (углубление).
- Не добавлять реальные токены, пароли, данные студентов.
- Не коммитить до показа diff'а пользователю.

---

## 12. Журнал рисков

| Риск | Как снизить |
|---|---|
| `CancelledError` проглатывается | явный `try/except CancelledError` + статус `cancelled` |
| Очередь растёт без лимита | `queue_limit` в конструкторе, тест на 4-ю постановку |
| Один провал останавливает все job | политика `collect-errors`, тест с ошибкой адаптера среди 20 |
| SQLite не виден после перезапуска | один файл `.db`, новый экземпляр `SqliteJobRepository` на том же пути |
| Потоки не дают ускорения для CPU | измерения покажут; отсутствие выигрыша — тоже результат (обосновать) |
| Пакет не импортируется в чистом venv | шаг 8.1 с `.venv-clean` |
| idempotency конфликт не обнаружен | проверка полей перед возвратом существующего job |

---

## 13. Definition of Done

- [ ] `python -m pytest -q` — зелёный.
- [ ] `python -m compileall -q src` — без ошибок.
- [ ] Пакет ставится в `.venv-clean` и импортируется (`lab3_executor`).
- [ ] Сценарии из §9 отмечены в `REPORT.md` галочками.
- [ ] 20 заданий с лимитом 3, переполненная очередь, отмена, тайм-аут, ошибка адаптера — все протестированы.
- [ ] idempotency_key: повтор, конфликт, новый ключ после failed — проверено.
- [ ] rollback при ошибке сохранения; чтение после перезапуска — проверено.
- [ ] Контрактные тесты проходят для in-memory и SQLite.
- [ ] Измерения wall time/throughput для последовательного и конкурентного режима записаны в `REPORT.md`.
- [ ] `README.md`, `AI_USAGE.md`, `REPORT.md` заполнены; углубление не заявлено.
- [ ] Коммит `stage-a` и итоговый коммит/тег `lab3` есть.
- [ ] На защите 준비но: отмена во время обработки, открытие отчёта после перезапуска, объяснение переходов статуса и границы транзакции.

---

**Примечание агента:** план написан под траекторию Python Core по умолчанию. Если на DG-0/DG-2 выбрана другая траектория (Backend: FastAPI + PostgreSQL + SQLAlchemy), переписать шаги 7.3–7.5 (HTTP маршруты вместо CLI) и 6.4 (asyncio вместо executor), оставив Фазы 0, 1, 5 и структуру тестов без изменений.