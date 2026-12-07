"""Публичный API пакета сравнения сходства этапа Б (ЛР 2)."""

from .ast_compare import ast_compare
from .comparison import compare, compare_corpus
from .corpus import build_corpus, build_pairs
from .errors import (
    AssignmentMismatchError,
    EmptyFeaturesError,
    SimilarityError,
    SelfMatchError,
    SyntaxErrorWrap,
    UnknownMethodError,
)
from .features import jaccard, ngrams
from .metrics import confusion_matrix, f1, precision, recall, share_undefined
from .models import CorpusEntry, Evidence, PairComparison, SimilarityResult
from .profile import profile
from .stream import JsonlStream
from .threshold import select_threshold
from .tokenizer import tokenize_source

__version__ = "0.2.0"

__all__ = [
    "SimilarityResult",
    "PairComparison",
    "CorpusEntry",
    "Evidence",
    "compare",
    "compare_corpus",
    "SimilarityError",
    "EmptyFeaturesError",
    "SyntaxErrorWrap",
    "SelfMatchError",
    "AssignmentMismatchError",
    "UnknownMethodError",
    "JsonlStream",
    "tokenize_source",
    "ngrams",
    "jaccard",
    "ast_compare",
    "build_corpus",
    "build_pairs",
    "select_threshold",
    "confusion_matrix",
    "precision",
    "recall",
    "f1",
    "share_undefined",
    "profile",
    "__version__",
]
