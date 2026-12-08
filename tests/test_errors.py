"""Тесты классификации ошибок ЛР 4 (шаг 6.2).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import pytest

from lab4_release.errors import PermanentError, RecoveryError, TransientError


def test_permanent_error_attributes_and_retryable():
    """PermanentError хранит code/message и имеет retryable=False."""
    err = PermanentError("PERMANENT", "invalid input")
    assert err.code == "PERMANENT"
    assert err.message == "invalid input"
    assert err.retryable is False
    assert isinstance(err, Exception)
    assert str(err) == "invalid input"


def test_transient_error_attributes_and_retryable():
    """TransientError хранит code/message и имеет retryable=True."""
    err = TransientError("TRANSIENT", "temporary failure")
    assert err.code == "TRANSIENT"
    assert err.message == "temporary failure"
    assert err.retryable is True


def test_recovery_error_attributes_and_retryable():
    """RecoveryError хранит code/message и имеет retryable=False."""
    err = RecoveryError("RECOVERY", "cannot recover")
    assert err.code == "RECOVERY"
    assert err.message == "cannot recover"
    assert err.retryable is False


def test_error_code_and_message_are_optional():
    """Код и сообщение можно задать опционально; позиционный вызов работает."""
    err = TransientError("TRANSIENT", "temporary failure")
    assert err.code == "TRANSIENT"
    assert err.message == "temporary failure"
    assert err.retryable is True

    defaulted = TransientError()
    assert defaulted.retryable is True
    defaulted_permanent = PermanentError()
    assert defaulted_permanent.retryable is False
