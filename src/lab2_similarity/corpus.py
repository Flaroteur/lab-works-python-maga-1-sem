"""Построение учебного корпуса и размеченных пар этапа Б.

Синтетический корпус: 3 задания по 12 сдач (36 всего), 10 студентов,
12 семейств (F1..F12). Поля `origin`, `derivation_relation` и
`template_only` описывают происхождение работ, а не вердикт о плагиате.
`score` в парах равен `None` (разметка без сравнения).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .models import CorpusEntry, PairComparison

ASSIGNMENT_IDS = ("a1", "a2", "a3")

# DG-12: семейства не пересекаются между настройкой и оценкой.
# F1..F6 -> настройка, F7..F12 -> оценка. Производные одной работы
# остаются внутри одного семейства, поэтому не попадают по обе стороны.
TUNING_FAMILIES = frozenset({"F1", "F2", "F3", "F4", "F5", "F6"})
EVAL_FAMILIES = frozenset({"F7", "F8", "F9", "F10", "F11", "F12"})

_FAMILIES_BY_ASSIGNMENT = {
    "a1": ("F1", "F2", "F7", "F8"),
    "a2": ("F3", "F4", "F9", "F10"),
    "a3": ("F5", "F6", "F11", "F12"),
}

_STUDENTS = tuple(f"S{i}" for i in range(1, 11))

_ORIGINS_DERIV = ("exact_copy", "reformatting", "renaming", "repeat_version")

_TPL_HEADER = "# Шаблон решения: учебный шаблон курса"
_TPL_FOOTER = "# Конец шаблона"


def _lines(*items: str) -> str:
    """Собрать исходный код из строк без лишнего ведущего пробела."""
    return "\n".join(items) + "\n"


def _variants(assignment_id: str) -> dict[str, str]:
    """Варианты кода одного задания по происхождению."""
    if assignment_id == "a1":
        base = _lines(
            "def average(numbers):",
            "    total = 0",
            "    count = 0",
            "    for n in numbers:",
            "        total = total + n",
            "        count = count + 1",
            "    return total / count",
        )
        rename = _lines(
            "def average(items):",
            "    s = 0",
            "    k = 0",
            "    for x in items:",
            "        s = s + x",
            "        k = k + 1",
            "    return s / k",
        )
        repeat = _lines(
            "def average(numbers):",
            "    total = 0.0",
            "    count = 0",
            "    for n in numbers:",
            "        total += n",
            "        count += 1",
            "    if count == 0:",
            "        return 0",
            "    return total / count",
        )
        independent = _lines(
            "def average(nums):",
            "    return sum(nums) / len(nums) if nums else 0",
        )
    elif assignment_id == "a2":
        base = _lines(
            "def find_max(values):",
            "    best = None",
            "    for v in values:",
            "        if best is None or v > best:",
            "            best = v",
            "    return best",
        )
        rename = _lines(
            "def find_max(items):",
            "    m = None",
            "    for x in items:",
            "        if m is None or x > m:",
            "            m = x",
            "    return m",
        )
        repeat = _lines(
            "def find_max(values):",
            "    best = values[0] if values else None",
            "    for v in values[1:]:",
            "        if v > best:",
            "            best = v",
            "    return best",
        )
        independent = _lines(
            "def find_max(nums):",
            "    return max(nums) if nums else None",
        )
    else:  # a3
        base = _lines(
            "def count_words(text):",
            "    words = text.split()",
            "    return len(words)",
        )
        rename = _lines(
            "def count_words(txt):",
            "    ws = txt.split()",
            "    return len(ws)",
        )
        repeat = _lines(
            "def count_words(text):",
            "    return len([w for w in text.split() if w])",
        )
        independent = _lines(
            "def count_words(text):",
            "    return len(text.split())",
        )

    if assignment_id == "a1":
        reformat = _lines(
            "def average(numbers):",
            "",
            "    total = 0",
            "    count = 0",
            "",
            "    for n in numbers:",
            "        total = total + n",
            "        count = count + 1",
            "",
            "    return total / count",
            "",
        )
    elif assignment_id == "a2":
        reformat = _lines(
            "def find_max(values):",
            "",
            "    best = None",
            "",
            "    for v in values:",
            "        if best is None or v > best:",
            "            best = v",
            "",
            "    return best",
            "",
        )
    else:
        reformat = _lines(
            "def count_words(text):",
            "",
            "    words = text.split()",
            "",
            "    return len(words)",
            "",
        )
    shared = _lines(_TPL_HEADER) + base + _lines(_TPL_FOOTER)
    exact = base

    return {
        "independent": independent,
        "exact_copy": exact,
        "reformatting": reformat,
        "renaming": rename,
        "repeat_version": repeat,
        "shared_template": shared,
    }


def _make_entry(
    assignment_id: str,
    family_id: str,
    seq: int,
    origin: str,
    student_id: str,
    variants: dict[str, str],
    base_time: datetime,
    offset_minutes: int,
) -> CorpusEntry:
    submission_id = f"{assignment_id}-{family_id}-{seq:02d}"
    return CorpusEntry(
        submission_id=submission_id,
        student_id=student_id,
        assignment_id=assignment_id,
        family_id=family_id,
        text=f"Решение задания {assignment_id}, семейство {family_id}, вариант {origin}.",
        code=variants[origin],
        origin=origin,
        timestamp=base_time + timedelta(minutes=offset_minutes),
    )


def build_corpus() -> list[CorpusEntry]:
    """36 сдач (3 задания x 12), 10 студентов, 12 семейств, уникальный код."""
    base_time = datetime(2026, 2, 10, 9, 0, 0, tzinfo=timezone(timedelta(hours=3)))
    variants_by_assignment = {aid: _variants(aid) for aid in ASSIGNMENT_IDS}

    entries: list[CorpusEntry] = []
    student_index = 0
    deriv_rotation = list(_ORIGINS_DERIV)
    offset = 0

    for assignment_id in ASSIGNMENT_IDS:
        variants = variants_by_assignment[assignment_id]
        for family_id in _FAMILIES_BY_ASSIGNMENT[assignment_id]:
            # seq 1: независимая базовая работа
            base_student = _STUDENTS[student_index % len(_STUDENTS)]
            student_index += 1
            entries.append(
                _make_entry(
                    assignment_id,
                    family_id,
                    1,
                    "independent",
                    base_student,
                    variants,
                    base_time,
                    offset,
                )
            )
            offset += 7

            # seq 2: производная (копия / переформатирование / переименование / повторная версия)
            deriv = deriv_rotation[(len(entries) // 3) % len(deriv_rotation)]
            deriv_student = (
                base_student
                if deriv == "repeat_version"
                else _STUDENTS[student_index % len(_STUDENTS)]
            )
            student_index += 1
            entries.append(
                _make_entry(
                    assignment_id,
                    family_id,
                    2,
                    deriv,
                    deriv_student,
                    variants,
                    base_time,
                    offset,
                )
            )
            offset += 7

            # seq 3: общий шаблон
            tpl_student = _STUDENTS[student_index % len(_STUDENTS)]
            student_index += 1
            entries.append(
                _make_entry(
                    assignment_id,
                    family_id,
                    3,
                    "shared_template",
                    tpl_student,
                    variants,
                    base_time,
                    offset,
                )
            )
            offset += 7

    return entries


# Размеченные пары: (submission_id_a, submission_id_b, derivation_relation, template_only).
# submission_id = "{assignment}-{family}-{seq:02d}".
_PAIRS_BY_ASSIGNMENT: dict[str, list[tuple[str, str, bool, bool]]] = {
    "a1": [
        # F1 (настройка): base <-> deriv (derivation)
        ("a1-F1-01", "a1-F1-02", True, False),
        # F2 (настройка): base <-> deriv
        ("a1-F2-01", "a1-F2-02", True, False),
        # F7 (оценка): base <-> deriv
        ("a1-F7-01", "a1-F7-02", True, False),
        # F8 (оценка): base <-> deriv
        ("a1-F8-01", "a1-F8-02", True, False),
        # shared_template между разными familiale одного задания -> template_only
        ("a1-F1-03", "a1-F2-03", False, True),
        ("a1-F2-03", "a1-F7-03", False, True),
        ("a1-F7-03", "a1-F8-03", False, True),
        # обычные (непроизводные, не шаблонные) пары
        ("a1-F1-01", "a1-F2-01", False, False),
        ("a1-F1-01", "a1-F7-01", False, False),
        ("a1-F2-01", "a1-F8-01", False, False),
        ("a1-F7-01", "a1-F8-01", False, False),
        ("a1-F1-01", "a1-F1-03", False, False),
        ("a1-F2-02", "a1-F7-02", False, False),
        ("a1-F8-02", "a1-F1-02", False, False),
        ("a1-F7-02", "a1-F2-02", False, False),
    ],
    "a2": [
        ("a2-F3-01", "a2-F3-02", True, False),
        ("a2-F4-01", "a2-F4-02", True, False),
        ("a2-F9-01", "a2-F9-02", True, False),
        ("a2-F10-01", "a2-F10-02", True, False),
        ("a2-F3-03", "a2-F4-03", False, True),
        ("a2-F4-03", "a2-F9-03", False, True),
        ("a2-F9-03", "a2-F10-03", False, True),
        ("a2-F3-01", "a2-F4-01", False, False),
        ("a2-F3-01", "a2-F9-01", False, False),
        ("a2-F4-01", "a2-F10-01", False, False),
        ("a2-F9-01", "a2-F10-01", False, False),
        ("a2-F3-01", "a2-F3-03", False, False),
        ("a2-F4-02", "a2-F9-02", False, False),
        ("a2-F10-02", "a2-F3-02", False, False),
        ("a2-F9-02", "a2-F4-02", False, False),
    ],
    "a3": [
        ("a3-F5-01", "a3-F5-02", True, False),
        ("a3-F6-01", "a3-F6-02", True, False),
        ("a3-F11-01", "a3-F11-02", True, False),
        ("a3-F12-01", "a3-F12-02", True, False),
        ("a3-F5-03", "a3-F6-03", False, True),
        ("a3-F6-03", "a3-F11-03", False, True),
        ("a3-F11-03", "a3-F12-03", False, True),
        ("a3-F5-01", "a3-F6-01", False, False),
        ("a3-F5-01", "a3-F11-01", False, False),
        ("a3-F6-01", "a3-F12-01", False, False),
        ("a3-F11-01", "a3-F12-01", False, False),
        ("a3-F5-01", "a3-F5-03", False, False),
        ("a3-F6-02", "a3-F11-02", False, False),
        ("a3-F12-01", "a3-F5-02", False, False),
    ],
}


def _pair_entry(
    submission_id_a: str,
    submission_id_b: str,
    assignment_id: str,
    derivation_relation: bool,
    template_only: bool,
) -> PairComparison:
    return PairComparison(
        submission_id_a=submission_id_a,
        submission_id_b=submission_id_b,
        assignment_id=assignment_id,
        derivation_relation=derivation_relation,
        template_only=template_only,
        score=None,
        evidence=[],
        template_info=None,
        method="token",
    )


def build_pairs() -> list[PairComparison]:
    """44 размеченные пары, score=None (разметка без сравнения)."""
    by_id: dict[str, CorpusEntry] = {e.submission_id: e for e in build_corpus()}
    pairs: list[PairComparison] = []
    for assignment_id, pair_specs in _PAIRS_BY_ASSIGNMENT.items():
        for a_id, b_id, derivation_relation, template_only in pair_specs:
            if a_id not in by_id or b_id not in by_id:
                raise ValueError(f"пару ссылается на неизвестную сдачу: {a_id}, {b_id}")
            if by_id[a_id].assignment_id != assignment_id or by_id[b_id].assignment_id != assignment_id:
                raise ValueError(f"пара не относится к заданию {assignment_id}: {a_id}, {b_id}")
            pairs.append(
                _pair_entry(
                    a_id,
                    b_id,
                    assignment_id,
                    derivation_relation,
                    template_only,
                )
            )
    return pairs


def tuning_set() -> list[CorpusEntry]:
    """Сдачи набора настройки (семейства F1..F6 по DG-12)."""
    return [e for e in build_corpus() if e.family_id in TUNING_FAMILIES]


def eval_set() -> list[CorpusEntry]:
    """Сдачи набора оценки (семейства F7..F12 по DG-12)."""
    return [e for e in build_corpus() if e.family_id in EVAL_FAMILIES]
