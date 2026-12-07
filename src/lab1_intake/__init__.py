"""Публичный API пакета приёма сдач."""

from .errors import ConflictError, FormatError, IntakeError, SchemaError
from .models import (
    AiDeclaration,
    Assignment,
    AnalysisContext,
    AnalysisReport,
    Evidence,
    Submission,
)
from .service import AcceptResult, ImportReport, IntakeService

__version__ = "0.1.0"
