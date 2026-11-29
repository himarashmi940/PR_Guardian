from unittest.mock import Mock

import pytest

from backend.app.github import GitHubAuthenticationError
from backend.app.workflows import pr_review_workflow


@pytest.fixture
def pull_request():
    return {
        "metadata": {
            "title": "Add config validation",
            "number": 17,
            "author": "octocat",
            "head_branch": "feature/config-validation",
            "base_branch": "main",
            "changed_files": 1,
        },
        "files": [
            {
                "filename": "src/config.py",
                "patch": '+print("temporary debug output")',
            }
        ],
    }


def _mock_fetcher(monkeypatch, fetcher):
    constructor = Mock(return_value=fetcher)
    monkeypatch.setattr(pr_review_workflow, "GitHubPRFetcher", constructor)
    return constructor


def test_workflow_fetches_and_reports_pull_request(monkeypatch, pull_request):
    fetcher = Mock()
    fetcher.fetch_pull_request.return_value = pull_request
    constructor = _mock_fetcher(monkeypatch, fetcher)

    report = pr_review_workflow.run_pr_review("octo/example", 17)

    assert "**Status:** Complete" in report
    assert "**Title:** `Add config validation`" in report
    assert "**Author:** `octocat`" in report
    assert "**Source branch:** `feature/config-validation`" in report
    assert "**Target branch:** `main`" in report
    assert "**Changed-file count:** 1" in report
    assert "Print statement" in report
    fetcher.fetch_pull_request.assert_called_once_with("octo/example", 17)
    constructor.assert_called_once_with()


def test_workflow_reports_clean_pull_request(monkeypatch, pull_request):
    pull_request["files"][0]["patch"] = "+value = 1"
    fetcher = Mock()
    fetcher.fetch_pull_request.return_value = pull_request
    _mock_fetcher(monkeypatch, fetcher)

    report = pr_review_workflow.run_pr_review("octo/example", 17)

    assert "**Status:** Complete" in report
    assert "No findings detected by the available static checks." in report


def test_workflow_handles_fetch_failure_without_exposing_exception(
    monkeypatch,
):
    fetcher = Mock()
    fetcher.fetch_pull_request.side_effect = GitHubAuthenticationError(
        "token=do-not-disclose"
    )
    _mock_fetcher(monkeypatch, fetcher)

    report = pr_review_workflow.run_pr_review("octo/example", 17)

    assert "**Status:** Not completed" in report
    assert "GitHub authentication failed." in report
    assert "do-not-disclose" not in report


@pytest.mark.parametrize(
    ("repository", "pr_number"),
    [
        ("", 17),
        (None, 17),
        ("octo/example", 0),
        ("octo/example", True),
        ("octo/example", "17"),
    ],
)
def test_workflow_rejects_malformed_input_without_fetching(
    monkeypatch, repository, pr_number
):
    constructor = Mock()
    monkeypatch.setattr(pr_review_workflow, "GitHubPRFetcher", constructor)

    report = pr_review_workflow.run_pr_review(repository, pr_number)

    assert "**Status:** Not completed" in report
    constructor.assert_not_called()
