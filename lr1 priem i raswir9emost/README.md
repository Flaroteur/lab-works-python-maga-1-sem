# ЛР 1 — Приём работ и расширяемые анализаторы

Пакет `lab1_intake`: src-layout, траектория **Python Core**, **основной** уровень.
Углубление не выполняется: entry points, тайминг-декоратор, Pydantic, HTTP/ORM,
ML/LLM-стабы, метаклассы и дескрипторы не добавляются.

## Траектория

Траектория: Python Core; Уровень: основной.

## Принятые допущения о контракте

Файлов `submissions.jsonl`, `invalid_submissions.jsonl`, `assignments.json` и памятки
с контрактом `Submission`/`AnalysisReport` в репозитории нет. Это проверено на старте
(см. `REPORT.md`). До появления реальных файлов источником истины служит задание
`ЛР_1_Приём_и_расширяемость.md` и зафиксированные ниже решения, подтверждённые пользователем.

### Схема `Submission` (DG-1)

| Поле | Тип | Правило |
|---|---|---|
| `submission_id` | `str` | непустой, уникален |
| `student_id` | `str` | непустой (пустой → `schema_error`) |
| `assignment_id` | `str` | непустой |
| `timestamp` | `str` → `datetime` | ISO 8601 с явным смещением; naive → `schema_error` |
| `text` | `str` | исходный текст, не изменяется |
| `code` | `str` | исходный код, не изменяется |
| `ai_declaration` | `object` | `{used: bool, description: str \| null}`; при `used=true` `description` непустой |

Неизвестное поле — жёсткая ошибка `schema_error` с именем поля (аналог `extra='forbid'`) — DG-3.

### Хеш записи (DG-4)

Хеш = `sha256` канонического JSON полей `text`, `code`, `ai_declaration`,
`assignment_id` с `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`.
`timestamp` в хеш **не входит**: пересдача того же решения с новым временем — дубликат.
Один JSONL-объект = одна версия сдачи; новая версия имеет новый `submission_id`.

### Ошибки и исходы приёма (DG-5, DG-6, DG-7)

Ошибки — доменные исключения с атрибутами `code`, `field`, `message`; CLI выводит их
как JSON, а не traceback:

| `code` | `field` | когда |
|---|---|---|
| `format_error` | `null` | невалидный JSON строки |
| `schema_error` | имя поля | отсутствует / пусто / неверный тип / неизвестное поле / naive timestamp / пустая AI-декларация при `used=true` |
| `id_conflict` | `submission_id` | тот же id, другой hash |

Исходы приёма: `accepted`, `duplicate`, `conflict`.
`duplicate` возвращает уже принятую сдачу, счётчик не растёт.
`conflict` не перезаписывает исходную запись.

Формат CLI-отчёта:

```json
{
  "accepted": ["s1", "s3"],
  "duplicate": ["s1"],
  "errors": [
    {"line": 2, "code": "format_error", "field": null, "message": "..."}
  ]
}
```

Exit code: `0`, если ошибок нет; `1`, если есть хотя бы одна. Невалидная строка не
прерывает импорт остальных.

### Контракт анализа (DG-8, DG-9, DG-10)

- `Analyzer.analyze(submission, context) -> AnalysisReport`, синхронно.
- `AnalysisReport`: `analyzer_id`, `analyzer_version`, `score`, `rubric_feedback`,
  `similarity`, `evidence`.
- `Evidence`: `field` (`"text"` или `"code"`), `start`, `end` — 1-based, inclusive,
  от исходного содержимого без переиндексации после фильтрации пустых строк.
- `Context`: `assignment: Assignment` + `source` через протокол, не конкретный класс.
- `LengthAnalyzer`: `score=None`, `similarity=None`, `rubric_feedback` — «N непустых
  строк текста/кода»; `evidence` — список диапазонов непустых строк.
- `TemplateAnalyzer`: `similarity` = совпавшие строки шаблона / всего строк шаблона;
  `score = similarity`; `rubric_feedback` содержит фразу, что совпадение разрешено;
  `evidence` — номера совпавших строк исходного `text`/`code`.
- Ошибка анализатора — `AnalyzerError(code="analyzer_error", ...)`, сервис ловит её и
  превращает в запись `errors` отчёта, не роняя весь прогон.

## Установка и запуск

**Установка.** Из корня репозитория:

```powershell
python -m pip install .
```

Для разработки (с dev-зависимостями, включая pytest):

```powershell
python -m pip install -e ".[dev]"
```

**Запуск CLI:**

```powershell
python -m lab1_intake.cli <путь_к_jsonl>
```

**Пример успешного импорта:**

```powershell
python -m lab1_intake.cli "tests\fixtures\valid.jsonl"
```

Вывод (JSON, exit 0):

```json
{
  "accepted": ["s1", "s2"],
  "duplicate": ["s1"],
  "errors": []
}
```

**Пример конфликтного импорта:**

```powershell
python -m lab1_intake.cli "tests\fixtures\invalid.jsonl"
```

Вывод (JSON, exit 1):

```json
{
  "accepted": ["s1"],
  "duplicate": [],
  "errors": [
    {"line": 1, "code": "format_error", "field": null, "message": "line 1: Expecting property name enclosed in double quotes: ..."},
    {"line": 3, "code": "id_conflict", "field": "submission_id", "message": "same submission_id with different content"}
  ]
}
```

Пакет `lab1_intake`: src-layout, траектория **Python Core**, **основной** уровень. Углубление не выполняется: entry points, тайминг-декоратор, Pydantic, HTTP/ORM, ML/LLM-стабы, метаклассы и дескрипторы не добавляются.
