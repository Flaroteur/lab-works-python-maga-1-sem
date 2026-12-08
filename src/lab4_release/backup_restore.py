"""Резервное копирование и восстановление файла SQLite с проверкой целостности
(шаг 7.3, Фаза 4).

Только стандартная библиотека: ``shutil``, ``sqlite3``, ``contextlib``, ``pathlib``.
"""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from .errors import RecoveryError

_INTEGRITY_OK = "ok"


def check_integrity(db_path: str | Path) -> bool:
    """Проверить целостность файла SQLite через ``PRAGMA integrity_check``.

    Возвращает ``True``, если результат проверки равен ``ok``.
    """
    try:
        with closing(sqlite3.connect(str(db_path))) as conn:
            row = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.DatabaseError:
        return False
    return row is not None and row[0] == _INTEGRITY_OK


def backup(db_path: str | Path, backup_path: str | Path) -> Path:
    """Скопировать файл SQLite в ``backup_path``.

    Родительские каталоги ``backup_path`` создаются при необходимости.
    Возвращает путь к копии. Если исходного файла нет — ``FileNotFoundError``.
    """
    source = Path(db_path)
    if not source.is_file():
        raise FileNotFoundError(f"источник не найден: {source}")
    destination = Path(backup_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def restore(backup_path: str | Path, db_path: str | Path) -> Path:
    """Восстановить файл SQLite из резервной копии поверх ``db_path``.

    Целостность копии проверяется ``PRAGMA integrity_check`` до копирования:
    при неудаче исходная ``db_path`` не перезаписывается и поднимается
    ``RecoveryError(code="integrity_check_failed")``. Возвращает путь к
    восстановленному файлу.
    """
    source = Path(backup_path)
    if not source.is_file():
        raise FileNotFoundError(f"копия не найдена: {source}")
    if not check_integrity(source):
        raise RecoveryError(
            code="integrity_check_failed",
            message=f"повреждённая копия не может быть восстановлена: {source}",
        )
    destination = Path(db_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination
