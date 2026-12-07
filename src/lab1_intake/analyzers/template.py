"""Анализатор шаблона: точное совпадение строк с allowed_template."""

from dataclasses import dataclass

from ..models import AnalysisContext, AnalysisReport, Evidence, Submission


@dataclass(frozen=True)
class TemplateAnalyzer:
    analyzer_id: str = "template"
    analyzer_version: str = "1.0.0"

    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport:
        template = context.assignment.allowed_template
        total = len(template)
        if total == 0:
            similarity = 0.0
            matched_unique: set[str] = set()
        else:
            positions = _line_positions(submission)
            matched_unique = {line for line in template if line in positions}
            similarity = len(matched_unique) / total

        evidence: list[Evidence] = []
        seen: set[str] = set()
        for line in template:
            if line in seen:
                continue
            seen.add(line)
            if line in positions:
                field, line_no = positions[line][0]
                evidence.append(Evidence(field=field, start=line_no, end=line_no))

        feedback = f"совпадение разрешено: {len(evidence)} из {total} строк шаблона найдено"
        return AnalysisReport(
            analyzer_id=self.analyzer_id,
            analyzer_version=self.analyzer_version,
            score=similarity,
            rubric_feedback=feedback,
            similarity=similarity,
            evidence=evidence,
        )


def _line_positions(submission: Submission) -> dict[str, list[tuple[str, int]]]:
    positions: dict[str, list[tuple[str, int]]] = {}
    for field, content in (("text", submission.text), ("code", submission.code)):
        for line_no, line in enumerate(content.splitlines(), 1):
            positions.setdefault(line, []).append((field, line_no))
    return positions
