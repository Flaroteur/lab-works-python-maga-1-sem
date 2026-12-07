# План выполнения ЛР 1 — «Приём работ и расширяемые анализаторы»

**Формат:** атомарные шаги для ИИ-агента. Каждый шаг: `цель → вход (что прочитать) → решение → действие → проверка → артефакт`.
**Область:** этап А + этап Б, **основной уровень**. Углубление не трогаем.
**Источник задания:** `ЛР_1_Приём_и_расширяемость.md` (и одноимённый PDF) в этой же папке.

---

## 0. Правила работы агента

1. Выполнять шаги строго по порядку. Не переходить к шагу `N+1`, пока не пройдена проверка шага `N`.
2. Перед каждым маркером **DG (decision gate)** остановиться и спросить пользователя. Не принимать решение молча.
3. Ни один шаг не должен создавать файлы вне папки lab1, если это явно не разрешено пользователем.
4. Не запускать код из сдач (задание прямо запрещает). Не читать `.env`, ключи, реальные работы студентов.
5. Не добавлять зависимости «на всякий случай». Для траектории Core — только stdlib + pytest в dev-группе.
6. Результат каждого шага — реальный файл или реально прошедшая команда. «Сделано мысленно» не считается.
7. Сохранять исходные данные неизменными: никаких `strip()`/мутаций по месту на входных объектах.
8. В конце каждой фазы показывать пользователю краткий отчёт: что сделано, что проверено, что осталось.

---

## 1. Жёсткие ограничения из задания (держать в голове)

| Ограничение | Где в задании | Как соблюдать |
|---|---|---|
| Не запускать принятый код | § «Входные данные и границы» | только чтение строк, никогда `exec`/`eval` |
| Входные данные не изменяются | Этап А | `frozen=True` датаклассы, копии списков, тест на неизменность |
| Различать format / schema / conflict | Этап А | 3 отдельных кода ошибки в `errors.py` |
| Дубликат не увеличивает число сдач, конфликт не перезаписывает | Этап А | репозиторий возвращает результат, а не молча перезаписывает |
| Домен не читает stdin, не ходит в HTTP | Этап А | CLI — единственный край, сервис принимает данные аргументами |
| Публичные функции аннотированы | Этап А | аннотации на всех публичных функциях/методах, проверка mypy/opional |
| Центральный сервис не ветвится по классам анализаторов | Этап Б | реестр фабрик `dict[str, Callable[[], Analyzer]]` |
| Контракт синхронный | Этап Б | `analyze(...)` без `async`; konkurrentный адаптер — ЛР 3 |
| Evidence относится к исходному содержимому | Этап Б | нумерация строк от оригинальных `text`/`code`, без переиндексации |
| Углубление не делаем | § «Углублённый уровень» | не добавлять entry points, тайминг-декоратор, Pydantic/ORM/HTTP, реальные ML/LLM |
| Не включать токены/пароли/реальные работы | § «Сдача» | в тестах только синтетические фикстуры |

---

## 2. Что должно получиться (целевое дерево)

```
<корень репозитория>/                      # проверки из AGENTS.md §5 запускаются отсюда
├── ЛР_1_Приём_и_расширяемость.md   # не трогать
├── ЛР_1_Приём_и_расширяемость.pdf   # не трогать
├── PLAN-LR1.md                     # этот план
├── pyproject.toml                  # src-layout, пакет, dev-зависимости
├── .gitignore                      # __pycache__, .venv*, .pytest_cache, dist, *.egg-info
├── src/
│   └── lab1_intake/
│       ├── __init__.py             # публичный API + __version__
│       ├── models.py               # Submission, Assignment, AnalysisReport, Context
│       ├── errors.py               # IntakeError и 3 подкласса
│       ├── parsing.py              # JSON-строка -> dict / FormatError
│       ├── validation.py           # dict -> Submission / SchemaError
│       ├── repository.py           # in-memory репозиторий, результат [accepted|duplicate|conflict]
│       ├── service.py              # приём: parse -> validate -> repo; анализ: registry -> analyzer
│       ├── registry.py             # реестр фабрик анализаторов
│       ├── sources.py              # JsonlSource (context manager), InMemorySource
│       ├── cli.py                  # чтение файла, JSON-отчёт
│       └── analyzers/
│           ├── __init__.py
│           ├── base.py             # Protocol Analyzer
│           ├── length.py           # LengthAnalyzer
│           └── template.py         # TemplateAnalyzer
└── tests/
    ├── conftest.py                 # фикстуры: валидная запись, assignment, источники
    ├── test_parsing.py
    ├── test_validation.py
    ├── test_repository.py
    ├── test_service.py
    ├── test_cli.py
    ├── test_sources.py
    ├── test_contract.py            # параметризованные контрактные тесты
    └── test_analyzers.py

lr1 priem i raswir9emost/
├── README.md                       # установка, запуск, принятые допущения
├── AI_USAGE.md                     # где и как использовался ИИ
└── REPORT.md                       # траектория, уровень, команды, измерения, ограничения
```

**DG-0.** Подтвердить имя пакета `lab1_intake` и траекторию. По умолчанию: **Python Core** (dataclass + Protocol + CLI). Если пользователь выбрал Backend или AI — заменить только шаги Фазы 3/5, каркас и контракт остаются теми же.

---

## 3. Фаза 0 — Разведка (без написания кода)

**Цель:** убрать неопределённость до первого коммита.

### 3.1 Прочитать исходники задания
- **Вход:** `ЛР_1_Приём_и_расширяемость.md` целиком; при расхождениях — PDF.
- **Действие:** выписать в отдельный список (в уме/в `REPORT.md` позже) все проверяемые требования из §§ «Приёмка этапа А», «Обязательные проверки», «Итоговый результат и защита».
- **Проверка:** список содержит 11 пунктов: valid, timestamp, student_id, unknown field, duplicate, conflict, broken JSON, analyzer error, resource release, evidence range, immutability.
- **Артефакт:** none (наблюдение).

### 3.2 Найти входные данные и памятку
- **Вход:** вся папка lab1, родительская папка, при необходимости `D:\plans`.
- **Команды (PowerShell):**
  - `Get-ChildItem -Recurse -File | Where-Object { $_.Name -match 'jsonl|json|памят|contract|\.md$' } | Select-Object FullName`
  - `Get-ChildItem 'D:\plans' -File -ErrorAction SilentlyContinue | Select-Object Name`
- **Ожидаемый результат на текущий момент:** файлов `submissions.jsonl`, `invalid_submissions.jsonl`, `assignments.json` и памятки с контрактом в репозитории **нет** (проверено: только md/pdf лаб).
- **Если найдены:** прочитать и зафиксировать точные поля/типы — это источник истины, допущения из §4 перезаписываются.
- **Если не найдены:** перейти к DG-1.
- **Артефакт:** список найденных/отсутствующих файлов в отчёте пользователю.

### 3.3 DG-1 — отсутствующий контракт
- **Вопрос пользователю:** «Файлов данных и памятки с контрактом в репозитории нет. Использовать описанные ниже допущения и зафиксировать их в README/REPORT, или вы пришлёте реальные файлы?»
- **Действие при согласии на допущения:** записать их в `README.md` разделом «Принятые допущения о контракте» **до** написания кода.
- **Проверка:** пользователь подтвердил; в README есть раздел допущений.

### 3.4 DG-2 — траектория
- См. DG-0. Подтвердить Core по умолчанию.
- **Проверка:** траектория зафиксирована в `REPORT.md` строкой `Траектория: Python Core; Уровень: основной`.

### 3.5 Проверить окружение
- **Команды:**
  - `python --version` (ожидаем 3.11+)
  - `git status --short` (ожидаем чистое/понимание текущих изменений)
  - `python -m pytest --version` (если нет — `python -m pip install -e ".[dev]"` на шаге 5.1)
- **Проверка:** версия Python ≥3.11; git-репозиторий есть.
- **Артефакт:** none.

---

## 4. Фаза 1 — Фиксация контракта (решения до кода)

**Цель:** чтобы агент не переписывал модель после написания тестов. Каждое решение — строка в README.

### 4.1 Схема `Submission` (каркас, уточняется по DG-1)

| Поле | Тип | Правило |
|---|---|---|
| `submission_id` | `str` | непустой, уникален |
| `student_id` | `str` | непустой (пустой → schema_error) |
| `assignment_id` | `str` | непустой |
| `timestamp` | `str` → `datetime` | ISO 8601 **с явным смещением**; naive → schema_error |
| `text` | `str` | исходный текст, не изменяется |
| `code` | `str` | исходный код, не изменяется |
| `ai_declaration` | `object` | `{used: bool, description: str|null}`; при `used=true`(description) непустой — понадобится на защите |

- **Решение DG-3:** статус `unknown field` = жёсткая ошибка (аналог `extra='forbid'`).
- **Решение DG-4:** что входит в hash: канонический JSON полей `text`, `code`, `ai_declaration`, `assignment_id` с `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`. Хеш = `sha256`. Timestamp в хеш **не входит** (пересдача того же решения с новым временем = дубликат).
- **Проверка:** решение записано, пользователь не возражает.

### 4.2 Коды ошибок

| code | field | когда |
|---|---|---|
| `format_error` | `null` | невалидный JSON строки |
| `schema_error` | имя поля | отсутствует / пусто / неверный тип / неизвестное поле / naive timestamp / пустая AI-декларация при `used=true` |
| `id_conflict` | `submission_id` | тот же id, другой hash |

- **Решение DG-5:** ошибки — доменные исключения с атрибутами `code`, `field`, `message`; CLI показывает их как JSON, а не traceback.
- **Проверка:** зафиксировано в README.

### 4.3 Результаты приёма

- Три исхода: `accepted`, `duplicate`, `conflict`.
- `duplicate` возвращает **уже принятую** сдачу (объект из репозитория), счётчик не растёт.
- `conflict` возвращает ошибку, исходная запись остаётся в репозитории без изменений.
- **Решение DG-6:** формат CLI-отчёта:
```json
{
  "accepted": ["s1", "s3"],
  "duplicate": ["s1"],
  "errors": [
    {"line": 2, "code": "format_error", "field": null, "message": "..."}
  ]
}
```
- **Решение DG-7:** exit code CLI = `0`, если ошибок нет, `1`, если есть хотя бы одна; невалидная строка не прерывает импорт.
- **Проверка:** формат зафиксирован; тест CLI будет сверять точную структуру.

### 4.4 Контракт анализа (этап Б)

- `Analyzer.analyze(submission, context) -> AnalysisReport` (синхронно).
- `AnalysisReport`: `analyzer_id: str`, `analyzer_version: str`, `score: float|null`, `rubric_feedback: str`, `similarity: float|null`, `evidence: list[Evidence]`.
- `Evidence`: `field: "text"|"code"`, `start: int`, `end: int`, **1-based, inclusive**, от исходного содержимого.
- `Context`: `assignment: Assignment` + `source` через `SourceProtocol` (не конкретный класс).
- **Решение DG-8:** `LengthAnalyzer` — `score=None`, `similarity=None`, `rubric_feedback` = «N непустых строк текста/кода», evidence = пустой список (диапазоны не нужны) **или** список диапазонов непустых строк — выбрать и записать. Рекомендуется: evidence = список диапазонов непустых строк, чтобы проверить границы.
- **Решение DG-9:** `TemplateAnalyzer` — `similarity = совпавшие_строки_шаблона / всего_строк_шаблона`; `score = similarity`; `rubric_feedback` содержит фразу, что совпадение разрешено; evidence = номера совпавших строк в исходном `text`/`code`.
- **Решение DG-10:** ошибка анализатора = исключение `AnalyzerError(code="analyzer_error", ...)`, которое сервис ловит и превращает в запись `errors` отчёта (аналогично приёму), не роняя весь прогон.
- **Проверка:** все 10 решений записаны в README; пользователь согласен.

### 4.5 Итог фазы
- **Артефакт:** `README.md` с разделами «Контракт и допущения».
- **Проверка:** агент может ответить на вопрос «что такое hash, similarity, evidence, exit code» не заглядывая в код.

---

## 5. Фаза 2 — Каркас пакета

### 5.1 `pyproject.toml`
- **Действие:** `[build-system] setuptools>=68`, `[project] name="lab1-intake"`, `version="0.1.0"`, `requires-python=">=3.11"`, `dependencies=[]`; `[project.optional-dependencies] dev=["pytest>=8"]`; `[tool.setuptools.packages.find] where=["src"]`.
- **Проверка:** `python -c "import tomllib,pathlib; d=tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8')); print(d['project']['name'], d['project']['requires-python'], d['tool']['setuptools']['packages']['find']['where'])"` разбор конфига без установки (install/import — на шаге 5.3).

### 5.2 `.gitignore`
- **Действие:** `__pycache__/`, `*.py[cod]`, `.venv*/`, `.pytest_cache/`, `dist/`, `*.egg-info/`.
- **Проверка:** `git status --short` не показывает мусор.

### 5.3 Пакет и пустые модули
- **Действие:** создать дерево из §2 с `__init__.py`; в `__init__.py` — `__version__ = "0.1.0"` и реэкспорт публичных Names (`Submission`, `AnalysisReport`, `Analyzer`, `IntakeService`, `IntakeError`).
- **Проверка:** `python -c "import lab1_intake; print(lab1_intake.__version__)"` → `0.1.0`.
- **Артефакт:** каркас.

### 5.4 Тестовая инфраструктура
- **Действие:** `tests/conftest.py` с фикстурами: `valid_record()` (dict), `assignment()` (с `allowed_template`), `make_record(**overrides)`, `tmp_jsonl()`.
- **Проверка:** `python -m pytest -q` → `no tests ran` (выход 5 допустим на этом шаге) либо сразу добавить один smoke-тест.
- **Артефакт:** `tests/conftest.py`.

---

## 6. Фаза 3 — Этап А: приём и валидация

### 6.1 `errors.py`
- **Действие:** базовый `IntakeError(Exception)` с полями `code: str`, `field: str|None`, `message: str`; подклассы `FormatError`, `SchemaError`, `ConflictError` с дефолтными кодами. `__str__` = `f"{code}@{field}: {message}"`.
- **Проверка:** `python -c "from lab1_intake.errors import SchemaError; e=SchemaError('student_id','empty'); print(e.code, e.field)"` → `schema_error student_id`.
- **Артефакт:** `src/lab1_intake/errors.py`.

### 6.2 `models.py` — `Submission`
- **Действие:** `@dataclass(frozen=True)` с полями из §4.1; `timestamp: datetime` (уже распарсенный), `text: str`, `code: str`, `ai_declaration: AiDeclaration` (тоже frozen dataclass). Поля `text/code` хранятся как есть (никаких `strip`).
- **Проверка:** попытка `s.text = "x"` вызывает `FrozenInstanceError` (быстрый self-check в `test_validation.py`).
- **Артефакт:** `models.py`.

### 6.3 `parsing.py`
- **Действие:** `parse_line(line: str, line_no: int) -> dict[str, Any]`; `json.loads`; при `JSONDecodeError` поднять `FormatError(field=None, message=f"line {line_no}: {exc}")`. Ничего не мутировать.
- **Решение:** не делать `line.strip()` для контента; `json.loads` сам допустит пробелы вокруг.
- **Проверка:** юнит-тест: валидная строка → dict; `'{bad'` → `FormatError` с номером строки в `message`.
- **Артефакт:** `parsing.py`, `tests/test_parsing.py`.

### 6.4 `validation.py` — единственная точка валидации
- **Действие:** `validate_record(record: dict[str, Any]) -> Submission`.
  - 6.4.1 проверить обязательные ключи; отсутствие → `SchemaError(field=key)`.
  - 6.4.2 проверить типы `str` для `submission_id/student_id/assignment_id/text/code`; пустые `submission_id/student_id/assignment_id` → `SchemaError`.
  - 6.4.3 проверить отсутствие неизвестных ключей → `SchemaError(field=key)`.
  - 6.4.4 `datetime.fromisoformat(timestamp)`; если `dt.tzinfo is None` → `SchemaError(field="timestamp")`; неверный формат → `SchemaError(field="timestamp")`.
  - 6.4.5 `ai_declaration`: dict, `used: bool`, `description: str|None`; при `used=true` пустой `description` → `SchemaError(field="ai_declaration.description")`.
  - 6.4.6 собрать `Submission(...)`; **не** изменять входной dict.
- **Важно:** эту функцию вызывают и CLI (через сервис), и напрямую в тестах — не дублировать логику.
- **Проверка:** тесты `test_validation.py` на каждый пункт + тест «исходный dict не изменился» (`copy.deepcopy` до/после).
- **Артефакт:** `validation.py`, `tests/test_validation.py`.

### 6.5 `repository.py`
- **Действие:** `class InMemoryRepository`: `self._items: dict[str, tuple[str, Submission]]`; `get(id)`, `count()`, `add(submission) -> AddResult` где `AddResult` — enum/frozen dataclass с `status` и `submission`.
  - нет id → сохранить `(hash_of(submission), submission)`, вернуть `accepted`.
  - есть id и hash совпал → вернуть `duplicate` + сохранённый объект.
  - есть id и hash отличается → вернуть `conflict`, **не перезаписывать**.
- **Действие:** `hash_of(submission)` — sha256 канонического JSON по DG-4, в `repository.py` или отдельном `hashing.py` (решить); рекомендуется `hashing.py` ради чистоты.
- **Проверка:** тесты: принять s1 → count=1; повторить s1 → duplicate, count=1; подать s1 с изменённым `code` → conflict, count=1, исходный объект в репозитории равен первому.
- **Артефакт:** `repository.py`, `hashing.py`, `tests/test_repository.py`.

### 6.6 `service.py` — приём
- **Действие:** `class IntakeService`: `self.repo`, метод `accept_line(line: str, line_no: int) -> AcceptResult` (parse → validate → repo), метод `accept_lines(lines: Iterable[str]) -> ImportReport`, метод `accept_record(record: dict)`. Публичные методы аннотированы. Внутри — только доменные вызовы, никакого `input()`/HTTP.
- **Решение DG-11:** `AcceptResult` = frozen dataclass `{status: Literal["accepted","duplicate","conflict"], submission: Submission|None, error: IntakeError|None}`.
- **Проверка:** тест: сервис принимает валидную строку; конфликт не меняет репозиторий; `format_error` не прерывает обработку остальных строк.
- **Артефакт:** `service.py`, `tests/test_service.py`.

### 6.7 `cli.py`
- **Действие:** `main(argv: Sequence[str] | None = None) -> int`: `argparse` с позиционным `path`; открыть файл в `utf-8`; `for i, line in enumerate(f, 1)` → `service.accept_line`; собрать отчёт по DG-6; `json.dump(..., ensure_ascii=False, indent=2)` в stdout; вернуть код по DG-7. Вызов `validation` только через сервис.
- **Проверка:** ручной прогон на синтетическом файле:
  - `python -m lab1_intake.cli tests/fixtures/valid.jsonl` → `accepted` содержит id, `errors` пуст, exit 0.
  - `python -m lab1_intake.cli tests/fixtures/invalid.jsonl` → в `errors` есть `format_error` с `line`, остальные строки обработаны, exit 1.
- **Артефакт:** `cli.py`, `tests/fixtures/*.jsonl`, `tests/test_cli.py`.

### 6.8 Тесты этапа А — полный набор
- **Действие:** написать тесты по таблице §10 (строки 1–8).
- **Проверка:** `python -m pytest -q tests/test_parsing.py tests/test_validation.py tests/test_repository.py tests/test_service.py tests/test_cli.py` → все зелёные.
- **Проверка (обязательная):** `python -c "from lab1_intake.service import IntakeService; import inspect; print(inspect.signature(IntakeService.accept_line))"` — аннотации на месте.

### 6.9 Контрольная точка
- **Действие:** показать пользователю результаты; получить Approval; сделать коммит `git add -A && git commit -m "lab1-stage-a: приём и валидация"`; при желании `git tag lab1-stage-a`.
- **Проверка:** `git status --short` пуст; `git log -1 --oneline` содержит `stage-a`.
- **Артефакт:** коммит.

---

## 7. Фаза 4 — Этап Б: контракты и расширения

### 7.1 `models.py` — дополнить
- **Действие:** добавить frozen датаклассы `Assignment(assignment_id, allowed_template: tuple[str,...], requirements: ...)`, `Evidence(field, start, end)`, `AnalysisReport(analyzer_id, analyzer_version, score, rubric_feedback, similarity, evidence)`.
- **Решение:** `Assignment.allowed_template` — кортеж строк, exact-match по строкам, не регулярки.
- **Проверка:** smoke-импорт всех имен из `lab1_intake`.

### 7.2 `analyzers/base.py` — протокол
- **Действие:**
```python
class Analyzer(Protocol):
    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport: ...
```
`AnalysisContext` — frozen dataclass с `assignment: Assignment` и `source: SourceProtocol` (интерфейс, не конкретный класс).
- **Решение:** протокол structural, наследование не используется — в README написать одним абзацем разницу (в задании прямо просят объяснить).
- **Проверка:** класс `Dummy` с методом `analyze(...)` подходит под протокол; `@runtime_checkable` — необязательно; достаточно, что реестр принимает любой объект с нужным методом.
- **Артефакт:** `analyzers/base.py`.

### 7.3 `sources.py` — два источника
- **Действие:**
  - `SourceProtocol`: `iter_submissions() -> Iterator[Submission]`, `__enter__`/`__exit__`.
  - `InMemorySource(items: Sequence[Submission])` — просто перебирает.
  - `JsonlSource(path: Path)` — открывает файл в `__enter__`, закрывает в `__exit__`; `iter_submissions()` читает по строкам через `parse_line` + `validate_record`, ошибки строки пропускает/собирает (решить DG-12).
- **Решение DG-12:** источник не валидирует повторно? Рекомендация: источник читает и валидирует, ошибки accumulates в `source.errors`, чтобы контрактный тест мог их проверить. Альтернатива — источник отдаёт только корректные. Выбрать и записать.
- **Проверка:** тест с подменой `builtins.open` или `__exit__`: файл закрыт после `with` и после `break` из цикла и после исключения внутри `with`.
- **Артефакт:** `sources.py`, `tests/test_sources.py`.

### 7.4 `analyzers/length.py`
- **Действие:** `class LengthAnalyzer` с атрибутами `analyzer_id="length"`, `analyzer_version="1.0.0"`. Считать строки, где `line.strip()` непуста, отдельно в `text` и `code`. `score=None`, `similarity=None`, `rubric_feedback` — human-readable строка с числами. `evidence` — по DG-8.
- **Важно:** нумерация строк от `submission.text.splitlines()` / `submission.code.splitlines()` без фильтрации до подсчёта индекса.
- **Проверка:** тест на смешанных строках (`"a\n\n  \nb"`) → 2 непустых; evidence (если включено) = `[{1,1},{4,4}]` — проверить границы.
- **Артефакт:** `analyzers/length.py`.

### 7.5 `analyzers/template.py`
- **Действие:** `class TemplateAnalyzer` (`analyzer_id="template"`, `version="1.0.0"`). Для каждой строки `assignment.allowed_template` искать **точное** совпадение среди строк `text`/`code`; `similarity` по DG-9; `score=similarity`; `rubric_feedback` содержит «совпадение разрешено»; `evidence` — List[Evidence] с 1-based индексами исходных строк.
- **Проверка:** тест: шаблон `["TODO: check", "pass"]`, текст содержит обе + мусор → similarity=1.0, evidence=[{1,1},{2,2}] (или фактические позиции); тест на частичное совпадение → 0.5.
- **Артефакт:** `analyzers/template.py`.

### 7.6 `registry.py`
- **Действие:** `REGISTRY: dict[str, Callable[[], Analyzer]] = {"length": LengthAnalyzer, "template": TemplateAnalyzer}`; `register(id, factory)`, `create(id) -> Analyzer`, unknown id → `AnalyzerError`.
- **Запрет:** в `service.py` не писать `if analyzer_id == "length"` / `isinstance`. Один вызов `registry.create(...)`.
- **Проверка:** тест с третьим `StubAnalyzer`, зарегистрированным через `register("stub", StubAnalyzer)`, — сервис работает без изменений (это же тренаж для защиты). `grep -n "isinstance\|== .length" src/lab1_intake/service.py` → пусто.
- **Артефакт:** `registry.py`, `tests/test_analyzers.py`.

### 7.7 `service.py` — анализ
- **Действие:** метод `analyze(submissions: Iterable[Submission], context: AnalysisContext, analyzer_id: str) -> AnalysisReport | ErrorReport` (уточнить тип по DG-10). Выбирает анализатор через `registry.create(analyzer_id)`, вызывает `analyze`, ловит `AnalyzerError`.
- **Проверка:** тест «ошибка анализатора»: `StubAnalyzer` бросает `AnalyzerError` → сервис возвращает struct с error, не роняя цикл.
- **Артефакт:** обновлённый `service.py`.

### 7.8 Контрактные тесты
- **Действие:** `tests/test_contract.py` — параметризация `pytest.mark.parametrize("source_factory", [in_memory_factory, jsonl_factory])` × `["length", "template"]`; для каждой комбинации проверить общий контракт: отчёт содержит `analyzer_id`, `analyzer_version`, `score`/`similarity` нужного типа, `evidence` в диапазоне `[1, len(original_lines)]`, исходный `Submission` не изменился. Там, где контракт неприменим (например, similarity для LengthAnalyzer), помечать `skip` явно, а не молча.
- **Проверка:** `python -m pytest -q tests/test_contract.py` — ≥4 параметров зелёными (2 источника × 2 анализатора).
- **Артефакт:** `test_contract.py`.

### 7.9 Проверка освобождения ресурса (отдельно!)
- **Действие:** тест `with JsonlSource(...) as src:` → `list(itertools.islice(src.iter_submissions(), 1))` (досрочный выход) → assert `src._file.closed is True`; второй тест — с исключением внутри `with` → тоже closed.
- **Проверка:** оба зелёные.
- **Артефакт:** в `tests/test_sources.py`.

### 7.10 Фаза Б — завершение
- **Проверка:** `python -m pytest -q` → все тесты зелёные; `grep` на отсутствие ветвления в сервисе пуст.
- **Артефакт:** готовый код этапа Б.

---

## 8. Фаза 5 — Итоговая проверка и сдача

### 8.1 Полный прогон
- **Команды:**
  - `python -m pytest -q`
  - `python -m pip install -e .` (в dev-env)
  - `python -m venv .venv-clean`
  - `.\.venv-clean\Scripts\python -m pip install .`
  - `.\.venv-clean\Scripts\python -c "import lab1_intake; print(lab1_intake.__version__)"`
  - `python -m lab1_intake.cli <valid.jsonl>` и `<invalid.jsonl>` — показать оба отчёта
- **Проверка:** всё зелёное; пакет импортируется в чистом venv.

### 8.2 Документы
- **Действие:** дописать `README.md` (установка, CLI, контракт, допущения, примеры), `AI_USAGE.md` (что генерировал ИИ, что проверено вручную), `REPORT.md` (траектория, уровень, выполненные требования по пунктам, команды проверки, измерения/объяснение, известные ограничения — отсутствие исходных данных и принятые допущения).
- **Проверка:** в отчёте явно указано, что углубление не выполнялось; есть оба демо-импорта (успешный и конфликтный).

### 8.3 Подготовка к защите (без реализации углубления)
- **Действие:** в `tests/test_analyzers.py` держать `StubAnalyzer` (или `AiDeclarationAnalyzer`, проверяющий непустую декларацию при `used=true`) как тестовый класс. На защите он переносится в отдельный модуль и регистрируется через `register(...)` без правки сервиса.
- **Проверка:** показать, что добавление третьего анализатора = один вызов `register` + новый файл; `service.py` не меняется.
- **Ограничение:** это не entry points (углубление), а обычный реестр основного уровня.

### 8.4 Коммит
- **Действие:** `git add -A && git commit -m "lab1: приём, контракты и анализаторы"`; `git tag lab1`.
- **Проверка:** `git status --short` пуст; тег есть.
- **Важно:** перед коммитом показать diff пользователю.

---

## 9. Матрица обязательных проверок → тесты

| # | Сценарий из задания | Тест | Ожидаемый результат |
|---|---|---|---|
| 1 | Валидный импорт | `test_service::test_valid_accept` | `accepted`, count=1 |
| 2 | Повреждённый JSON | `test_parsing::test_bad_json`, `test_cli::test_bad_line_continues` | `format_error` с номером строки, остальные обработаны |
| 3 | Неверные типы | `test_validation::test_wrong_types` | `schema_error` с именем поля |
| 4 | Дубликат | `test_repository::test_duplicate` | те же id+hash → `duplicate`, count не растёт |
| 5 | Конфликт | `test_repository::test_conflict` | другой hash → `conflict`, запись не перезаписана |
| 6 | Неверный timestamp (naive) | `test_validation::test_naive_timestamp` | `schema_error@timestamp` |
| 7 | Пустой student_id | `test_validation::test_empty_student` | `schema_error@student_id` |
| 8 | Неизвестное поле | `test_validation::test_unknown_field` | `schema_error@<field>` |
| 9 | Ошибка анализатора | `test_analyzers::test_analyzer_error` | error в отчёте, прогон продолжается |
| 10 | Освобождение ресурса | `test_sources::test_close_on_exit/break/exception` | `file.closed is True` |
| 11 | Диапазоны evidence | `test_contract::test_evidence_in_range` | `1 <= start <= end <= len(original)` |
| 12 | Неизменность исходного объекта | `test_validation::test_input_unchanged`, `test_contract::test_submission_unchanged` | deepcopy equals |

**Проверка перед сдачей:** прогнать эти 12 сценариев по именам и отметить в `REPORT.md` галочками. Количество тестов не заменяет сценарии — в отчёте писать именно сценарии.

---

## 10. Что посмотреть / почитать (по моментам времени)

| Когда | Тема | Зачем |
|---|---|---|
| Перед 5.1 | `pyproject.toml`, src-layout (packaging.python.org) | чтобы пакет ставился в чистое окружение |
| Перед 6.2 | `dataclasses`: `frozen=True`, `field` | неизменяемость модели |
| Перед 6.4 | `datetime.fromisoformat`, `tzinfo` | корректная проверка временной зоны |
| Перед 6.5 | `hashlib.sha256`, `json.dumps(sort_keys=True)` | стабильный хеш независимо от порядка ключей |
| Перед 6.7 | `argparse`, `json.dump(ensure_ascii=False)` | CLI и кириллица в выводе |
| Перед 7.2 | `typing.Protocol`, `@runtime_checkable` (docs.python.org) | структурная типизация вместо наследования |
| Перед 7.3 | `contextlib` / протокол контекстного менеджера `__enter__/__exit__` | гарантированное закрытие файла |
| Перед 7.8 | `pytest.mark.parametrize` | один набор контрактных тестов на 2 источника × 2 анализатора |
| Перед 8.2 | `git tag`, conventional commit suffix `stage-a` / `lab-N` | требования сдачи |

Источник API-фактов: официальная документация Python/pytest, не память агента. При сомнении в сигнатуре — проверить `python -c "import inspect; print(inspect.signature(...))"`.

---

## 11. Чего НЕ делать

- Не подключать Pydantic/SQLAlchemy/FastAPI, HTTP, ORM — это чужие траектории.
- Не делать entry points, тайминг-декоратор, config_hash, ML/LLM-стабы — углубление.
- Не добавлять метаклассы и дескрипторы искусственно (задание прямо говорит).
- Не писать `if analyzer_id == ...` в сервисе.
- Не запускать код из сдач, не использовать `eval`/`exec`.
- Не менять исходные объекты и не переиндексировать строки после фильтрации.
- Не коммитить до показа diff'а пользователю.
- Не выдумывать «реальные работы студентов» — только синтетические фикстуры.

---

## 12. Журнал рисков

| Риск | Как снизить |
|---|---|
| Нет входных файлов и памятки → неверные поля | DG-1, зафиксировать допущения в README до кода |
| Разная трактовка hash/similarity/evidence | DG-4, DG-8, DG-9 + тесты на границы |
| Файл не закроется при `break` | отдельный тест с `__exit__` (7.9) |
| Сервис «случайно» ветвится по анализатору | `grep` на `isinstance`/`== "length"` + тест со third analyzer |
| Контрактные тесты превратятся в копию реализаций | параметризовать по общему контракту, skip только явно |
| Пакет не поставится в чистое окружение | шаг 8.1 с отдельным `.venv-clean` |

---

## 13. Definition of Done

- [ ] `python -m pytest -q` — зелёный.
- [ ] Пакет ставится в `.venv-clean` и импортируется.
- [ ] CLI показывает успешный и конфликтный импорт.
- [ ] 12 сценариев из §9 отмечены в `REPORT.md`.
- [ ] `README.md`, `AI_USAGE.md`, `REPORT.md` заполнены; углубление не заявлено.
- [ ] Коммит `stage-a` и итоговый коммит/тег `lab1` есть.
- [ ] Третий анализатор подключается через `register(...)` без правки сервиса (демо к защите).

---

**Примечание агента:** план написан под траекторию Python Core по умолчанию. Если на DG-0/DG-2 выбрана другая траектория — переписать шаги 6.2–6.7 (Pydantic/адаптер) или 6.2/7.5 (manifest, config_hash, stub модели), оставив Фазы 0, 1, 5 и структуру тестов без изменений.
