import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    file_name: str
    category: str
    severity: str
    explanation: str
    suggested_fix: str


@dataclass(frozen=True)
class ReviewReport:
    status: str
    title: str = ""
    author: str = ""
    source_branch: str = ""
    target_branch: str = ""
    changed_file_count: int | None = None
    findings: tuple[Finding, ...] = ()
    error_message: str = ""


_FINDING_PATTERN = re.compile(
    r"^- \*\*(HIGH|MEDIUM|LOW) — (.+):\*\* (.*)$"
)
_FILE_PATTERN = re.compile(r"^### `(.*)`$")
_FIX_PATTERN = re.compile(r"^\s+- Suggested fix: (.*)$")
_ESCAPED_MARKDOWN_PATTERN = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>])")


def _read_inline_value(line: str, prefix: str) -> str:
    value = line[len(prefix) :].strip()
    if value.startswith("`") and value.endswith("`"):
        value = value[1:-1]
    return value.replace("&#96;", "`")


def _unescape_markdown(value: str) -> str:
    return _ESCAPED_MARKDOWN_PATTERN.sub(r"\1", value).replace("&#96;", "`")


def parse_review_report(markdown: str) -> ReviewReport:
    """Parse the stable Markdown report emitted by the PR review workflow."""
    if not isinstance(markdown, str):
        return ReviewReport(
            status="Not completed",
            error_message="The review report could not be read.",
        )

    fields = {
        "title": "**Title:** ",
        "author": "**Author:** ",
        "source_branch": "**Source branch:** ",
        "target_branch": "**Target branch:** ",
    }
    values: dict[str, str] = {}
    status = "Not completed"
    changed_file_count = None
    lines = markdown.splitlines()
    status_line_index = -1

    for index, line in enumerate(lines):
        if line.startswith("**Status:** "):
            status = line.removeprefix("**Status:** ").strip()
            status_line_index = index
        for field, prefix in fields.items():
            if line.startswith(prefix):
                values[field] = _read_inline_value(line, prefix)
        if line.startswith("**Changed-file count:** "):
            try:
                changed_file_count = int(
                    line.removeprefix("**Changed-file count:** ").strip()
                )
            except ValueError:
                changed_file_count = None

    if status != "Complete":
        message = next(
            (
                line.strip()
                for line in lines[status_line_index + 1 :]
                if line.strip()
            ),
            "The review could not be completed.",
        )
        return ReviewReport(
            status=status,
            error_message=message,
        )

    findings: list[Finding] = []
    current_file = ""
    for line in lines:
        file_match = _FILE_PATTERN.match(line)
        if file_match:
            current_file = _unescape_markdown(file_match.group(1))
            continue

        finding_match = _FINDING_PATTERN.match(line)
        if finding_match and current_file:
            findings.append(
                Finding(
                    file_name=current_file,
                    severity=finding_match.group(1),
                    category=finding_match.group(2),
                    explanation=finding_match.group(3),
                    suggested_fix="",
                )
            )
            continue

        fix_match = _FIX_PATTERN.match(line)
        if fix_match and findings:
            previous = findings[-1]
            findings[-1] = Finding(
                file_name=previous.file_name,
                category=previous.category,
                severity=previous.severity,
                explanation=previous.explanation,
                suggested_fix=fix_match.group(1),
            )

    return ReviewReport(
        status=status,
        title=values.get("title", ""),
        author=values.get("author", ""),
        source_branch=values.get("source_branch", ""),
        target_branch=values.get("target_branch", ""),
        changed_file_count=changed_file_count,
        findings=tuple(findings),
    )
