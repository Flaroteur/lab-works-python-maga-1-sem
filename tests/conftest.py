"""Фикстуры ЛР 1 и ЛР 2: обычные словари, без импортов из пакетов."""

import json

import pytest


def _base_record():
    return {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr1",
        "timestamp": "2026-01-15T10:00:00+03:00",
        "text": "alpha\n\nbeta",
        "code": "x = 1\n\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }


@pytest.fixture
def valid_record():
    return _base_record()


@pytest.fixture
def make_record():
    def _make(**overrides):
        record = _base_record()
        record.update(overrides)
        return record

    return _make


@pytest.fixture
def assignment():
    return {
        "assignment_id": "lr1",
        "allowed_template": ["TODO: check", "pass"],
        "requirements": ["non-empty text", "template lines"],
    }


@pytest.fixture
def tmp_jsonl(tmp_path):
    path = tmp_path / "submissions.jsonl"
    path.write_text(json.dumps(_base_record(), ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _base_entry():
    return {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr2",
        "family_id": "f1",
        "text": "alpha\n\nbeta",
        "code": "x = 1\nprint(x)",
        "origin": "independent",
        "timestamp": "2026-01-15T10:00:00+03:00",
    }


@pytest.fixture
def valid_entry():
    return _base_entry()


@pytest.fixture
def make_entry():
    def _make(**overrides):
        entry = _base_entry()
        entry.update(overrides)
        return entry

    return _make


@pytest.fixture
def tmp_corpus_jsonl(tmp_path):
    path = tmp_path / "corpus.jsonl"
    path.write_text(json.dumps(_base_entry(), ensure_ascii=False) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def tmp_pairs_jsonl(tmp_path):
    path = tmp_path / "pairs.jsonl"
    path.write_text("{}", encoding="utf-8")
    return path


@pytest.fixture
def tuning_set():
    return [_base_entry()]


@pytest.fixture
def eval_set():
    return [_base_entry()]
