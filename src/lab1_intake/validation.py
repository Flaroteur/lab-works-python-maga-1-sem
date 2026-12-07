"""Единственная точка валидации записи сдачи."""

from datetime import datetime
from typing import Any

from .errors import SchemaError
from .models import AiDeclaration, Submission

REQUIRED_FIELDS = (
    "submission_id",
    "student_id",
    "assignment_id",
    "timestamp",
    "text",
    "code",
    "ai_declaration",
)
STRING_FIELDS = ("submission_id", "student_id", "assignment_id", "text", "code")
NON_EMPTY_FIELDS = ("submission_id", "student_id", "assignment_id")
AI_FIELDS = ("used", "description")


def validate_record(record: dict[str, Any]) -> Submission:
    for key in REQUIRED_FIELDS:
        if key not in record:
            raise SchemaError(field=key, message="missing required field")

    for key in record:
        if key not in REQUIRED_FIELDS:
            raise SchemaError(field=key, message="unknown field")

    for key in STRING_FIELDS:
        value = record[key]
        if not isinstance(value, str):
            raise SchemaError(field=key, message="must be a string")
        if key in NON_EMPTY_FIELDS and not value.strip():
            raise SchemaError(field=key, message="must not be empty")

    raw_timestamp = record["timestamp"]
    if not isinstance(raw_timestamp, str):
        raise SchemaError(field="timestamp", message="must be an ISO 8601 string with offset")
    try:
        timestamp = datetime.fromisoformat(raw_timestamp)
    except ValueError as exc:
        raise SchemaError(field="timestamp", message=str(exc)) from exc
    if timestamp.tzinfo is None:
        raise SchemaError(field="timestamp", message="timezone offset is required")

    declaration = record["ai_declaration"]
    if not isinstance(declaration, dict):
        raise SchemaError(field="ai_declaration", message="must be an object")
    for key in declaration:
        if key not in AI_FIELDS:
            raise SchemaError(field=f"ai_declaration.{key}", message="unknown field")
    if "used" not in declaration:
        raise SchemaError(field="ai_declaration.used", message="missing required field")
    if "description" not in declaration:
        raise SchemaError(field="ai_declaration.description", message="missing required field")
    used = declaration["used"]
    description = declaration["description"]
    if not isinstance(used, bool):
        raise SchemaError(field="ai_declaration.used", message="must be a boolean")
    if description is not None and not isinstance(description, str):
        raise SchemaError(field="ai_declaration.description", message="must be a string or null")
    if used and (description is None or not description.strip()):
        raise SchemaError(field="ai_declaration.description", message="must not be empty when used=true")

    return Submission(
        submission_id=record["submission_id"],
        student_id=record["student_id"],
        assignment_id=record["assignment_id"],
        timestamp=timestamp,
        text=record["text"],
        code=record["code"],
        ai_declaration=AiDeclaration(used=used, description=description),
    )
