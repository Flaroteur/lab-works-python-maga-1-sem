"""Анализатор длины: подсчёт непустых строк текста и кода."""

from dataclasses import dataclass

from ..models import AnalysisContext, AnalysisReport, Evidence, Submission


@dataclass(frozen=True)
class LengthAnalyzer:
    analyzer_id: str = "length"
    analyzer_version: str = "1.0.0"

    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport:
        text_ranges = _non_empty_ranges(submission.text.splitlines())
        code_ranges = _non_empty_ranges(submission.code.splitlines())
        text_count = sum(end - start + 1 for start, end in text_ranges)
        code_count = sum(end - start + 1 for start, end in code_ranges)
        evidence = [
            Evidence(field="text", start=start, end=end) for start, end in text_ranges
        ] + [
            Evidence(field="code", start=start, end=end) for start, end in code_ranges
        ]
        feedback = f"{text_count} непустых строк текста, {code_count} непустых строк кода"
        return AnalysisReport(
            analyzer_id=self.analyzer_id,
            analyzer_version=self.analyzer_version,
            score=None,
            rubric_feedback=feedback,
            similarity=None,
            evidence=evidence,
        )


def _non_empty_ranges(lines: list[str]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    start: int | None = None
    for index, line in enumerate(lines, 1):
        if line.strip():
            if start is None:
                start = index
        elif start is not None:
            ranges.append((start, index - 1))
            start = None
    if start is not None:
        ranges.append((start, len(lines)))
    return ranges
