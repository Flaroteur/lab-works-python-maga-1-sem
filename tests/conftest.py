"""Фикстуры ЛР 1: обычные словари, без импортов из lab1_intake."""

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
