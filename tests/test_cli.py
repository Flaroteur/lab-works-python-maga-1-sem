"""Тесты CLI импорта."""

import json
from pathlib import Path

import pytest

from lab1_intake.cli import main

VALID_FIXTURE = Path(__file__).parent / "fixtures" / "valid.jsonl"
INVALID_FIXTURE = Path(__file__).parent / "fixtures" / "invalid.jsonl"


def test_valid_file(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(VALID_FIXTURE)])
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["accepted"] == ["s1", "s2"]
    assert report["errors"] == []


def test_invalid_file(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(INVALID_FIXTURE)])
    assert code == 1
    report = json.loads(capsys.readouterr().out)
    assert any(e["line"] == 1 and e["code"] == "format_error" for e in report["errors"])
    assert any(e["line"] == 3 and e["code"] == "id_conflict" for e in report["errors"])


def test_duplicate_in_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "dup.jsonl"
    path.write_text(VALID_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    code = main([str(path)])
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["duplicate"] == ["s1"]


def test_output_is_valid_json(capsys: pytest.CaptureFixture[str]) -> None:
    main([str(VALID_FIXTURE)])
    out = capsys.readouterr().out
    report = json.loads(out)
    assert set(report) == {"accepted", "duplicate", "errors"}
