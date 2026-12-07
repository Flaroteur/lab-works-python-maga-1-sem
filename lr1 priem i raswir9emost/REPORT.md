# Отчёт по ЛР 1

Траектория: Python Core; Уровень: основной.

Углубление не выполнялось: entry points, тайминг-декоратор, Pydantic, HTTP/ORM,
ML/LLM-стабы, метаклассы и дескрипторы не добавляются.

## Статус

Все фазы плана выполнены:
- Этап А — коммит `662a16e lab1-stage-a: приём и валидация`
- Этап Б — коммит `bdcff14 lab1: приём, контракты и анализаторы`
- Фаза 5 — шаги 8.1 (полный прогон), 8.2 (документы), 8.3, 8.4

Тег: `lab1`.

## Выполненные требования (12 сценариев из §9 плана)

| # | Сценарий | Тест | Ожидаемый результат | Статус |
|---|---|---|---|---|
| 1 | Валидный импорт | `test_service::test_valid_accept` | `accepted`, count=1 | [x] |
| 2 | Повреждённый JSON | `test_parsing::test_bad_json`, `test_cli::test_bad_line_continues` | `format_error` с номером строки, остальные обработаны | [x] |
| 3 | Неверные типы | `test_validation::test_wrong_types` | `schema_error` с именем поля | [x] |
| 4 | Дубликат | `test_repository::test_duplicate` | `duplicate`, count не растёт | [x] |
| 5 | Конфликт | `test_repository::test_conflict` | `conflict`, запись не перезаписана | [x] |
| 6 | Неверный timestamp (naive) | `test_validation::test_naive_timestamp` | `schema_error@timestamp` | [x] |
| 7 | Пустой `student_id` | `test_validation::test_empty_student` | `schema_error@student_id` | [x] |
| 8 | Неизвестное поле | `test_validation::test_unknown_field` | `schema_error@<field>` | [x] |
| 9 | Ошибка анализатора | `test_analyzers::test_analyzer_error` | `error` в отчёте, прогон продолжается | [x] |
| 10 | Освобождение ресурса | `test_sources::test_close_on_exit/break/exception` | `file.closed is True` | [x] |
| 11 | Диапазоны evidence | `test_contract::test_evidence_in_range` | `1 ≤ start ≤ end ≤ len(original)` | [x] |
| 12 | Неизменность исходного объекта | `test_validation::test_input_unchanged`, `test_contract::test_submission_unchanged` | deepcopy equals | [x] |

## Команды проверки

- `python -m pytest -q` → `39 passed`, 0.31s
- `python -m compileall -q src` → без ошибок
- `python -m pip install .` (из корня) → установка успешна
- `python -m venv .venv-clean` + `.\.venv-clean\Scripts\python -c "import lab1_intake; print(lab1_intake.__version__)"` → `0.1.0`
- `python -m lab1_intake.cli "tests\fixtures\valid.jsonl"` → `accepted ["s1", "s2"]`, `duplicate ["s1"]`, `errors []`, exit 0
- `python -m lab1_intake.cli "tests\fixtures\invalid.jsonl"` → `errors` line 1 (`format_error`) + line 3 (`id_conflict`), exit 1

## Измерения

- 39 тестов, 0.31с полного прогона.
- Пакет `lab1_intake` версии 0.1.0.

## Известные ограничения

- Исходные данные `submissions.jsonl`, `invalid_submissions.jsonl`, `assignments.json` и памятка с контрактом отсутствуют в репозитории — схема полей принята по допущению, зафиксирована в `README.md` до написания кода.
- CLI не перехватывает `FileNotFoundError` при несуществующем пути (traceback вместо JSON) — по заданию не требуется.
- Углубление не выполнялось (entry points, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы, дескрипторы).

## Git

- коммиты `662a16e lab1-stage-a` и `bdcff14 lab1`, тег `lab1`.
