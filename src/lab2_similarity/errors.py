"""Доменные ошибки сравнения сходства этапа Б."""


class SimilarityError(Exception):
    """Базовая ошибка домена сходства с атрибутами code и message."""

    code: str = "similarity_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class EmptyFeaturesError(SimilarityError):
    code = "empty_features"


class SyntaxErrorWrap(SimilarityError):
    code = "syntax_error"


class SelfMatchError(SimilarityError):
    code = "self_match"


class AssignmentMismatchError(SimilarityError):
    code = "assignment_mismatch"


class UnknownMethodError(SimilarityError):
    code = "unknown_method"
