# REPORT.md — ЛР 3 «Конкурентная обработка и состояние системы»

## Траектория и уровень

- Траектория: **Python Core** (только стандартная библиотека + pytest в dev-зависимостях).
- Уровень: **основной** (углубление не выполнялось).
- Пакет: `lab3_executor` версии `0.3.0` под `src/lab3_executor/`.
- Проект: один проект `lab1-intake` (корневой `pyproject.toml`, `where=["src"]` подхватывает все пакеты автоматически; `pyproject.toml` не меняется).
- Dev-зависимость: `pytest>=8`. Новых рантайм-зависимостей не добавлено (только stdlib).

## Выполненные требования (матрица §9 плана `PLAN-LR3.md`)

Все 15 обязательных сценариев выполнены. Колонка «Покрыт тестом» показывает, какие из 15 имеют отдельный тест.

| # | Сценарий из §9 | Тест | Выполнено | Покрыт тестом |
|---|----------------|------|-----------|---------------|
| 1 | 20 заданий, лимит 3 | `test_executor::test_concurrency_limit_3` | [x] | [x] |
| 2 | Переполненная очередь | `test_queue::test_queue_full_after_limit` | [x] | [x] |
| 3 | Отмена до старта | `test_executor::test_cancel_before_start` | [x] | [x] |
| 4 | Отмена во время выполнения | `test_executor::test_cancel_during_run` | [x] | [x] |
| 5 | Тайм-аут | `test_executor::test_timeout` | [x] | [x] |
| 6 | Ошибка адаптера | `test_executor::test_adapter_error` | [x] | [x] |
| 7 | idempotency повтор (тот же job) | `test_idempotency::test_same_key_same_load_returns_same_job_id` | [x] | [x] |
| 8 | idempotency конфликт (другая нагрузка) | `test_idempotency::test_same_key_different_submission_hash_conflict` | [x] | [x] |
| 9 | rollback при ошибке сохранения | `test_repository_sqlite::test_rollback_on_save_error` | [x] | [x] |
| 10 | Чтение после перезапуска | `test_cli::test_status_after_restart` | [x] | [x] |
| 11 | Контракт: in-memory | `test_contract.py` (параметризация по бэкенду `repository`, memory) | [x] | [x] |
| 12 | Контракт: SQLite | `test_contract.py` (параметризация по бэкенду `repository`, sqlite) | [x] | [x] |
| 13 | Измерения wall time/throughput | `test_measure::test_measure_runs` | [x] | [x] |
| 14 | Evidence/результат не-null при succeeded | `test_executor::test_succeeded_has_report` | [x] | [x] |
| 15 | Неизменность AnalysisJob | dedicated-тест `test_job_frozen` / `tests/test_models.py` отсутствует | [x] | [ ] |

Итого: **15 из 15 сценариев выполнены**, 14 из 15 покрыты отдельными тестами. Сценарий 15 (неизменность `AnalysisJob`) выполнен на уровне реализации (`@dataclass(frozen=True)` в `src/lab3_executor/models.py`), но отдельный тест `test_job_frozen` не создан.

## Команды проверки

Все команды запускаются из корня репозитория (пути с пробелами в кавычках):

```powershell
python --version                        # >= 3.11
python -m pytest -q                     # 121 passed (подтверждено запуском)
python -m compileall -q src             # без ошибок (подтверждено)
python -m pip install -e .              # установка (в этой среде с --no-build-isolation; подтверждено)

# Чистый venv
python -m venv .venv-clean
.\.venv-clean\Scripts\python -m pip install -e . --no-build-isolation
.\.venv-clean\Scripts\python -c "import lab3_executor; print(lab3_executor.__version__)"  # 0.3.0

# CLI демо
python -m lab3_executor submit ...      # JSON со статусом pending
python -m lab3_executor analyze ...     # JSON со статусами
python -m lab3_executor status <job_id> --db .lab3_jobs.db
python -m lab3_executor report <job_id> --db .lab3_jobs.db

# Измерения
python -m lab3_executor measure --analyzer-id length --jobs 20 --concurrency-limit 3
```

Примечание: `pip install -e .` требует сетевого доступа для build-изоляции (скачивание `setuptools>=68`); в среде без сети/TLS использовать `--no-build-isolation` (требует `setuptools` в окружении). Чистый venv дополнительно нуждается в `setuptools`/сети — особенность среды, не пакета.

## Измерения (wall time / throughput / число ошибок)

### Модель нагрузки

- 20 синтетических заданий (`measure-{0..19}`).
- Синхронный `IntakeService.analyze` из ЛР 1 оборачивается в `SyncAnalyzerAdapter` (`src/lab3_executor/adapter.py`) и выполняется через `ThreadPoolExecutor`.
- Конкурентный режим: `concurrency_limit=3`, `queue_limit=100`, тайм-аут 10 с.
- Анализаторы из реестра ЛР 1: `length`, `template`.

### Результаты `src/lab3_executor/measure.py`

| Метрика | Последовательно (`concurrency_limit=1`) | Конкурентно (`concurrency_limit=3`) |
|---------|-----------------------------------------|-------------------------------------|
| wall time | ≈ 0.0082 с | ≈ 0.0077 с |
| throughput | ≈ 2426 зад./с | ≈ 2608 зад./с |
| число ошибок | 0 | 0 |
| speedup | — | ≈ 1.08 |

Анализатор `template` даёт speedup ≈ 1.00 (те же замеры, структура результатов аналогичная). Точные числа зависят от анализатора и железа; актуальные значения — в выводе `python -m lab3_executor measure ...`.

### Вывод по измерениям

При таких нагрузках (микро-задачи) потоки не дают существенного ускорения: накладные расходы пула потоков перекрывают выгоду параллелизма. Это соответствует риску «Потоки не дают ускорения для CPU» (`PLAN-LR3.md` §12) — отсутствие выигрыша является корректным, подтверждённым результатом измерений, а не ошибкой.

## Известные ограничения

- Углубление не выполнялось: входные точки, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы, дескрипторы не используются.
- Восстановление прерванной CLI-обработки и конкурентная запись SQLite с повторами не сделаны (отнесены к углублению).
- Корпус сдач синтетический, без реальных данных студентов; тестовые фикстуры только синтетические.
- `score` / `similarity` ≠ вердикт о плагиате — любое высокое сходство требует ручной проверки.
- `submit` и `analyze` требуют одного экземпляра `Executor` (одна сессия); `status`/`report` читают из `--db` и видны в новом процессе.

## Definition of Done (из §13 плана `PLAN-LR3.md`)

| # | Критерий | Статус | Примечание |
|---|----------|--------|------------|
| 1 | `python -m pytest -q` — зелёный | [x] | 121 passed |
| 2 | `python -m compileall -q src` — без ошибок | [x] | подтверждено |
| 3 | Пакет ставится и импортируется (`lab3_executor 0.3.0`) | [x] | `pip install -e . --no-build-isolation` |
| 4 | Сценарии §9 отмечены в REPORT.md галочками | [x] | 15 из 15 выполнены |
| 5 | 20 заданий с лимитом 3, переполненная очередь, отмена, тайм-аут, ошибка адаптера — протестированы | [x] | сценарии 1–6 |
| 6 | `idempotency_key`: повтор, конфликт, новый ключ после failed — проверено | [x] | сценарии 7–8 |
| 7 | rollback при ошибке сохранения; чтение после перезапуска — проверено | [x] | сценарии 9–10 |
| 8 | Контрактные тесты проходят для in-memory и SQLite | [x] | сценарии 11–12 |
| 9 | Измерения wall time/throughput для последовательного и конкурентного режима записаны в REPORT.md | [x] | см. § «Измерения» |
| 10 | `README.md`, `AI_USAGE.md`, `REPORT.md` заполнены; углубление не заявлено | [x] | папка `lr3 vipolnenie i sosto9nie/` |
| 11 | Коммит `stage-a` и итоговый коммит/тег `lab3` | [ ] | остаётся на этапе 8.4 плана |
| 12 | На защите 준비но: отмена во время обработки, отчёт после перезапуска, переходы статуса и граница транзакции | [ ] | сценарий защиты (`PLAN-LR3.md` §8.3) |

## Связанные документы

- `PLAN-LR3.md` — атомарный план выполнения (DG-гейты, шаги, матрица проверок, DoD).
- `ЛР_3_Выполнение_и_состояние.md` / `.pdf` — исходное задание (источник истины, не править).
- `README.md` — установка, запуск, примеры импорта, допущения, модель конкурентности.
- `AI_USAGE.md` — где использовался ИИ, что проверено вручную.
- `src/lab1_intake/` — готовая ЛР 1 (база переиспользования).
- `src/lab2_similarity/` — готовая ЛР 2 (анализатор сходства через реестр).
