from pathlib import Path

from streamlit.testing.v1 import AppTest

import backend.app.workflows.pr_review_workflow as workflow
from dashboard.components import parse_review_report


def test_review_button_calls_workflow_and_displays_download(monkeypatch):
    calls = []
    report_text = """# PR Review Report

**Status:** Complete
**Title:** `Sample PR`
**Author:** `octocat`
**Source branch:** `feature`
**Target branch:** `main`
**Changed-file count:** 0

## Review findings

No findings detected by the available static checks.
"""

    def fake_review(repository, number):
        calls.append((repository, number))
        return report_text

    monkeypatch.setattr(workflow, "run_pr_review", fake_review)
    app_path = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.text_input[0].set_value("owner/repo")
    app.number_input[0].set_value(7)
    app.button[0].click().run()

    assert calls == [("owner/repo", 7)]
    assert not app.exception
    assert [message.value for message in app.success] == ["Review completed."]
    assert len(app.get("download_button")) == 1


def test_parses_workflow_metadata_and_findings():
    markdown = """# PR Review Report

**Status:** Complete
**Title:** `Improve validation`
**Author:** `octocat`
**Source branch:** `feature/validation`
**Target branch:** `main`
**Changed-file count:** 2

## Review findings

### `src/validation.py`

- **HIGH — Unsafe call:** A dynamic call was detected.
  - Suggested fix: Replace it with explicit dispatch.
"""

    report = parse_review_report(markdown)

    assert report.status == "Complete"
    assert report.title == "Improve validation"
    assert report.author == "octocat"
    assert report.source_branch == "feature/validation"
    assert report.target_branch == "main"
    assert report.changed_file_count == 2
    assert len(report.findings) == 1
    assert report.findings[0].file_name == "src/validation.py"
    assert report.findings[0].severity == "HIGH"
    assert report.findings[0].suggested_fix == "Replace it with explicit dispatch."


def test_parses_clean_and_failed_workflow_reports():
    clean_report = parse_review_report(
        """# PR Review Report

**Status:** Complete
**Title:** `Docs update`
**Author:** `octocat`
**Source branch:** `docs`
**Target branch:** `main`
**Changed-file count:** 1

## Review findings

No findings detected by the available static checks.
"""
    )
    failed_report = parse_review_report(
        """# PR Review Report

**Status:** Not completed

GitHub authentication failed.
"""
    )

    assert clean_report.findings == ()
    assert failed_report.status == "Not completed"
    assert failed_report.error_message == "GitHub authentication failed."
