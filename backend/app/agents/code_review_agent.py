import ast
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

Severity = Literal["LOW", "MEDIUM", "HIGH"]


@dataclass(frozen=True)
class ReviewFinding:
    file_name: str
    category: str
    severity: Severity
    explanation: str
    suggested_fix: str


_SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"""(?i)\b(?:api[_-]?key|secret|token|password|passwd|client[_-]?secret|access[_-]?key)\b\s*[:=]\s*["'](?P<value>[^"'\r\n]{8,})["']"""
)
_SECRET_PLACEHOLDER_PATTERN = re.compile(
    r"(?i)^(?:never[-_ ]log[-_ ]this[-_ ]token|sensitive[-_ ]response[-_ ]content)$"
)
_HIGH_CONFIDENCE_SECRET_PATTERNS = (
    re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b"
    ),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
_DEBUG_PATTERN = re.compile(
    r"\b(?:breakpoint\s*\(|pdb\.set_trace\s*\(|console\.(?:log|debug)\s*\(|"
    r"from\s+pdb\s+import\b|import\s+pdb\b)"
)
_PRINT_PATTERN = re.compile(r"\bprint\s*\(")
_TODO_PATTERN = re.compile(r"\b(?:TODO|FIXME)\b", re.IGNORECASE)
_UNSAFE_PATTERN = re.compile(r"\b(?:eval|exec)\s*\(")
_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+\-.!|>])")


def _contains_potential_secret(text: str) -> bool:
    if any(pattern.search(text) for pattern in _HIGH_CONFIDENCE_SECRET_PATTERNS):
        return True
    return any(
        not _SECRET_PLACEHOLDER_PATTERN.fullmatch(match.group("value").strip())
        for match in _SECRET_ASSIGNMENT_PATTERN.finditer(text)
    )


def _is_cli_main_output(source: str) -> bool:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False

    main_function = next(
        (
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "main"
        ),
        None,
    )
    if main_function is None:
        return False

    guarded_main_call = any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        and any(
            isinstance(comparator, ast.Constant)
            and comparator.value == "__main__"
            for comparator in node.test.comparators
        )
        and any(
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name)
            and child.func.id == "main"
            for child in ast.walk(node)
        )
        for node in tree.body
    )
    if not guarded_main_call:
        return False

    print_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]
    return bool(print_calls) and all(
        main_function.lineno <= call.lineno <= main_function.end_lineno
        for call in print_calls
    )


def _validate_input(
    pull_request: object,
) -> tuple[Mapping[str, Any], list[Mapping[str, Any]]]:
    if not isinstance(pull_request, Mapping):
        raise TypeError("Pull request data must be a mapping.")

    metadata = pull_request.get("metadata")
    if not isinstance(metadata, Mapping):
        raise TypeError("Pull request metadata must be a mapping.")
    title = metadata.get("title")
    if title is not None and not isinstance(title, str):
        raise TypeError("Pull request title must be a string.")

    files = pull_request.get("files")
    if not isinstance(files, list):
        raise TypeError("Changed files must be provided as a list.")

    validated_files: list[Mapping[str, Any]] = []
    for changed_file in files:
        if not isinstance(changed_file, Mapping):
            raise TypeError("Each changed file must be a mapping.")
        filename = changed_file.get("filename")
        if not isinstance(filename, str):
            raise TypeError("Each changed file filename must be a string.")
        if not filename:
            raise ValueError("Each changed file must have a filename.")
        for field in ("patch", "content"):
            value = changed_file.get(field)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"Changed-file {field} must be a string.")
        validated_files.append(changed_file)

    return metadata, validated_files


def _added_lines(patch: str) -> str:
    return "\n".join(
        line[1:]
        for line in patch.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )


def _add_finding(
    findings: list[ReviewFinding],
    filename: str,
    category: str,
    severity: Severity,
    explanation: str,
    suggested_fix: str,
) -> None:
    findings.append(
        ReviewFinding(
            file_name=filename,
            category=category,
            severity=severity,
            explanation=explanation,
            suggested_fix=suggested_fix,
        )
    )


def _analyze_files(files: list[Mapping[str, Any]]) -> list[ReviewFinding]:
    findings: list[ReviewFinding] = []
    for changed_file in files:
        filename = changed_file["filename"]
        patch = changed_file.get("patch")
        content = changed_file.get("content")
        scan_text = _added_lines(patch) if patch else ""
        if not scan_text and content:
            scan_text = content

        if _contains_potential_secret(scan_text):
            _add_finding(
                findings,
                filename,
                "Potential hardcoded secret",
                "HIGH",
                "A value resembling a hardcoded credential was detected; its value is intentionally omitted.",
                "Remove the literal and load the credential from a protected environment or secret manager.",
            )
        is_documentation = filename.lower().endswith(
            (".md", ".markdown", ".rst", ".txt")
        )
        print_source = content if content is not None else scan_text
        if not is_documentation and _DEBUG_PATTERN.search(scan_text):
            _add_finding(
                findings,
                filename,
                "Debug statement",
                "LOW",
                "A debugger or console debugging statement appears in the changed code.",
                "Remove the debugging statement before merging.",
            )
        if (
            _PRINT_PATTERN.search(scan_text)
            and not is_documentation
            and not _is_cli_main_output(print_source)
        ):
            _add_finding(
                findings,
                filename,
                "Print statement",
                "LOW",
                "A print statement appears in the changed code and may be leftover diagnostic output.",
                "Remove it or use the project's logger at an appropriate level.",
            )
        if not is_documentation and _TODO_PATTERN.search(scan_text):
            _add_finding(
                findings,
                filename,
                "TODO/FIXME marker",
                "LOW",
                "A TODO or FIXME marker appears in the changed code.",
                "Complete the work or track it explicitly before merging.",
            )
        if not is_documentation and _UNSAFE_PATTERN.search(scan_text):
            _add_finding(
                findings,
                filename,
                "Dynamic code execution",
                "HIGH",
                "A call to eval() or exec() can execute dynamically supplied code.",
                "Replace dynamic execution with safe parsing or explicit dispatch.",
            )

        if content is not None and filename.lower().endswith(".py"):
            try:
                ast.parse(content, filename=filename)
            except SyntaxError:
                _add_finding(
                    findings,
                    filename,
                    "Python syntax error",
                    "HIGH",
                    "The available Python source content contains a syntax error.",
                    "Correct the syntax and validate the file with a Python parser.",
                )

    return findings


def analyze_pull_request(pull_request: object) -> list[ReviewFinding]:
    """Return static review findings for a payload from GitHubPRFetcher.

    Only added patch lines are scanned when a diff is available. Optional
    ``content`` fields enable Python syntax checks; no PR code is executed.
    """
    _, files = _validate_input(pull_request)
    return _analyze_files(files)


def _escape_markdown(value: str) -> str:
    single_line = " ".join(value.splitlines())
    return _MARKDOWN_SPECIALS.sub(r"\\\1", single_line)


def generate_markdown_report(pull_request: object) -> str:
    """Analyze a fetched pull request and render its findings as Markdown."""
    metadata, files = _validate_input(pull_request)
    findings = _analyze_files(files)
    title = metadata.get("title") or "Pull request"

    report = [f"# Code review: {_escape_markdown(title)}", "", "## Findings", ""]
    if not findings:
        report.append("No findings detected by the available static checks.")
        return "\n".join(report)

    findings_by_file: dict[str, list[ReviewFinding]] = {}
    for finding in findings:
        findings_by_file.setdefault(finding.file_name, []).append(finding)

    for filename, file_findings in findings_by_file.items():
        report.extend((f"### `{_escape_markdown(filename)}`", ""))
        for finding in file_findings:
            report.append(
                f"- **{finding.severity} — {finding.category}:** "
                f"{finding.explanation}"
            )
            report.append(f"  - Suggested fix: {finding.suggested_fix}")
        report.append("")

    return "\n".join(report).rstrip()
