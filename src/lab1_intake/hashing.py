"""Стабильный хеш сдачи для обнаружения дубликатов и конфликтов."""

import hashlib
import json
from dataclasses import asdict

from .models import Submission


def hash_submission(submission: Submission) -> str:
    payload = {
        "text": submission.text,
        "code": submission.code,
        "ai_declaration": asdict(submission.ai_declaration),
        "assignment_id": submission.assignment_id,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
