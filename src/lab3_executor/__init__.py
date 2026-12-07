"""Публичный API пакета исполнения этапа А (ЛР 3)."""

from .executor import Executor
from .models import AnalysisJob, JobResult, JobStatus
from .repository import JobRepository

__version__ = "0.3.0"

__all__ = [
    "AnalysisJob",
    "JobStatus",
    "JobResult",
    "Executor",
    "JobRepository",
    "__version__",
]
