"""Тесты backup/restore файла SQLite (шаг 7.3, Фаза 4).

Все фикстуры — синтетические, только стандартная библиотека + pytest.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from lab4_release.backup_restore import backup, check_integrity, restore
from lab4_release.errors import RecoveryError

_TABLE_DDL = "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT)"


def _make_db(path: Path, rows: list[tuple[int, str]]) -> None:
    """Создать SQLite-файл с таблицей и синтетическими строками."""
    with closing(sqlite3.connect(str(path))) as conn:
        conn.execute(_TABLE_DDL)
        conn.executemany("INSERT INTO students (id, name) VALUES (?, ?)", rows)
        conn.commit()


def _read_rows(path: Path) -> list[tuple[int, str]]:
    with closing(sqlite3.connect(str(path))) as conn:
        return conn.execute("SELECT id, name FROM students ORDER BY id").fetchall()


def test_backup_restore(tmp_path: Path) -> None:
    """backup → restore: данные после восстановления совпадают с исходными."""
    src = tmp_path / "source.db"
    bkp = tmp_path / "backups" / "source.db"
    original_rows = [(1, "synthetic"), (2, "data")]
    _make_db(src, original_rows)

    result = backup(src, bkp)
    assert result == bkp
    assert bkp.is_file()
    assert check_integrity(bkp) is True

    # изменяем исходную БД
    with closing(sqlite3.connect(str(src))) as conn:
        conn.execute("INSERT INTO students (id, name) VALUES (3, 'changed')")
        conn.commit()

    restored = restore(bkp, src)
    assert restored == src
    assert _read_rows(src) == original_rows
    assert check_integrity(src) is True


def test_backup_missing_source(tmp_path: Path) -> None:
    """Отсутствующий исходный файл → FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        backup(tmp_path / "nonexistent.db", tmp_path / "copy.db")


def test_restore_integrity_failure(tmp_path: Path) -> None:
    """Повреждённый (не-SQLite) файл как backup → RecoveryError, исходная БД не перезаписана."""
    src = tmp_path / "source.db"
    _make_db(src, [(1, "intact")])

    corrupt = tmp_path / "corrupt.db"
    corrupt.write_text("this is not a sqlite database", encoding="utf-8")

    with pytest.raises(RecoveryError) as exc:
        restore(corrupt, src)
    assert exc.value.code == "integrity_check_failed"

    assert _read_rows(src) == [(1, "intact")]
    assert check_integrity(src) is True


def test_parent_dirs_created(tmp_path: Path) -> None:
    """Родительские каталоги backup_path создаются автоматически."""
    src = tmp_path / "source.db"
    _make_db(src, [(1, "x")])

    nested = tmp_path / "a" / "b" / "c" / "copy.db"
    result = backup(src, nested)

    assert result == nested
    assert nested.is_file()
    assert (tmp_path / "a" / "b" / "c").is_dir()
