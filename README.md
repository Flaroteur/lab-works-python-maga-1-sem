# lab-works-python-maga-1-sem

Лабораторные работы по Python, магистратура МАИ, 1 семестр. Траектория — **Python Core**, уровень — **основной**; углубление (entry points, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы, дескрипторы, durable-очередь, outbox, canary-оценка и т. п.) не выполнялось. Код работает только на стандартной библиотеке; pytest — dev-зависимость.

## Окружение и установка

- Python ≥ 3.11 (в этой среде — `Python 3.12.8`).
- Установка из корня репозитория (все четыре пакета подхватываются через `where = ["src"]`):

```powershell
python -m pip install -e ".[dev]"
```

Сборка wheel и установка в чистое окружение (релиз ЛР 4):

```powershell
python -m build --wheel
python -m venv --clear .venv-clean
.\.venv-clean\Scripts\python -m pip install dist\lab1_intake-0.1.0-py3-none-any.whl
```

Имя дистрибутива — `lab1_intake-0.1.0` (одна корневая сборка на четыре пакета, DG-2 плана ЛР 4), а не `lab4_release-0.4.0`.

## Лабораторные работы

| № | Папка | Пакет (версия) | Суть | Статус / тег | Отчёт |
|---|-------|----------------|------|--------------|-------|
| 1 | `lr1 priem i raswir9emost/` | `lab1_intake` (0.1.0) | Приём работ, валидация, хеш, анализаторы (length, template) | `lab1` | `lr1 …/REPORT.md` |
| 2 | `lr2 shodstvo i ocenka/` | `lab2_similarity` (0.2.0) | Сходство сдач: токенные 3-граммы, Jaccard, AST-нормализация, метрики, профилирование | `lab2` (stage-a: `lab2-stage-a`) | `lr2 …/REPORT.md` |
| 3 | `lr3 vipolnenie i sosto9nie/` | `lab3_executor` (0.3.0) | Конкурентное выполнение анализа, очередь, тайм-ауты, отмена, SQLite-состояние, CLI | `lab3` (stage-a: `lab3-stage-a`) | `lr3 …/REPORT.md` |
| 4 | `lr4 nadejnost i reliz/` | `lab4_release` (0.4.0) | Надёжность и релиз: retry/backoff, crash-точки, восстановление, plugin API, TeacherDecision, backup/restore | `lab4` (stage-a: `lab4-stage-a`) | `lr4 …/REPORT.md` |

Все четыре пакета живут в одном проекте `lab1-intake` (корневой `pyproject.toml`, `where = ["src"]`), общие dev-зависимости — `pytest>=8`. Рантайм-зависимостей нет (только stdlib).

## Архитектура

```
src/
├── lab1_intake/      # ЛР 1: модели, валидация, репозиторий, сервис, CLI, анализаторы
├── lab2_similarity/  # ЛР 2: токенизация, 3-граммы, Jaccard, AST, метрики
├── lab3_executor/    # ЛР 3: Executor, JobRepository (in-memory/SQLite), адаптер
└── lab4_release/     # ЛР 4: retry, crash/recovery, plugins, backup/restore, CLI
```

Доменный слой не читает stdin, не делает HTTP и не знает про HTTP-статусы/ORM; единственный «край» — `cli.py`. Валидация в одном месте; расширение анализаторов только через реестр фабрик (`REGISTRY`/`register`/`create`), без `if analyzer_id == ...` в центральном сервисе.

## Команды проверки

Из корня репозитория (пути с пробелами — в кавычках):

```powershell
python --version                       # >= 3.11 (факт: 3.12.8)
python -m pip install -e ".[dev]"
python -m pytest -q                    # 179 passed in 5.92s
python -m compileall -q src            # без ошибок
```

CLI-демо по лабораторным:

```powershell
python -m lab1_intake.cli "tests\fixtures\valid.jsonl"
python -m lab2_similarity.cli tests\fixtures\corpus.jsonl
python -m lab3_executor submit submissions.jsonl --db .lab3_jobs.db --analyzer-id length --config-hash cfg-v1 --idempotency-key demo-1 --concurrency-limit 3 --queue-limit 10 --timeout 5.0
python -m lab4_release --help
```

Чистое окружение:

```powershell
python -m venv .venv-clean
.\.venv-clean\Scripts\python -m pip install .
.\.venv-clean\Scripts\python -c "import lab1_intake; print(lab1_intake.__version__)"   # 0.1.0
```

## Документация и отчёты

- Планы: `lrN …/PLAN-LR1.md` … `PLAN-LR4.md` (атомарные шаги, decision gate, матрицы проверок).
- Отчёты: `lrN …/REPORT.md` (траектория, уровень, измерения, известные ограничения, отметки сценариев).
- Использование ИИ: `lrN …/AI_USAGE.md`.
- Исходные задания: `lrN …/ЛР_N_*.md` и `.pdf` — **источник истины, не править**.

## Известные ограничения

- Углубление не выполнялось ни в одной лабораторной (см. выше).
- Корпусы сдач синтетические: реальные работы студентов, токены, пароли и секреты в репозитории не хранятся; код из сдач не исполняется.
- `score` / `similarity` ≠ вердикт о плагиате/ИИ-авторстве — любое высокое сходство требует ручной проверки.
- TLS/CA: в этой среде `pip install build` может падать из-за переменной окружения `CURL_CA_BUNDLE` (путь к сертификатам PostgreSQL). Переменная не хранится в репозитории; при необходимости: `Remove-Item Env:CURL_CA_BUNDLE`. Чистый venv и `pip install -e .` могут требовать `--no-build-isolation`.
- Восстановление прерванной CLI-обработки и конкурентная запись SQLite с повторами (ЛР 3) не сделаны — отнесены к углублению.

## Git

- Коммиты/теги: `lab1`, `lab2` (`lab2-stage-a`), `lab3` (`lab3-stage-a`), `lab4` (`lab4-stage-a`).
- Не коммитить: `.venv*`, `__pycache__`, `.pytest_cache`, `dist`, `*.egg-info`, `*.db`, секреты.

## Что не сделано

Корневой `README.md` — единственное изменение этой задачи: исходные задания, исходники, тесты и отчёты лабораторных не трогались. Риски: числа проверок актуальны на момент запуска (`pytest 179 passed`, `compileall` без ошибок); при изменении кода они могут устареть.