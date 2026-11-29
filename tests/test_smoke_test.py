from unittest.mock import Mock

import pytest

from backend.app.github import (
    GitHubAPIError,
    GitHubAuthenticationError,
    GitHubConfigurationError,
    GitHubNetworkError,
    GitHubPermissionError,
    GitHubRateLimitError,
    InvalidPullRequestError,
    InvalidRepositoryError,
    smoke_test,
)


@pytest.fixture
def fetch_result():
    return {
        "metadata": {
            "title": "Improve validation",
            "state": "open",
            "author": "octocat",
            "base_branch": "main",
            "head_branch": "feature/validation",
            "changed_files": 2,
        },
        "files": [
            {"filename": "src/validation.py"},
            {"filename": "tests/test_validation.py"},
        ],
    }


def test_main_displays_pull_request_details(monkeypatch, capsys, fetch_result):
    fetcher = Mock()
    fetcher.fetch_pull_request.return_value = fetch_result
    fetcher_constructor = Mock(return_value=fetcher)
    monkeypatch.setattr(smoke_test, "GitHubPRFetcher", fetcher_constructor)

    result = smoke_test.main(["octo/example", "12"])

    output = capsys.readouterr().out
    assert result == 0
    assert "Title: Improve validation" in output
    assert "State: open" in output
    assert "Author: octocat" in output
    assert "Base branch: main" in output
    assert "Head branch: feature/validation" in output
    assert "Changed-file count: 2" in output
    assert "- src/validation.py" in output
    assert "- tests/test_validation.py" in output
    fetcher_constructor.assert_called_once_with()
    fetcher.fetch_pull_request.assert_called_once_with("octo/example", 12)


@pytest.mark.parametrize("pull_request_number", ["abc", "0", "-2"])
def test_main_rejects_invalid_pull_request_numbers(pull_request_number, capsys):
    with pytest.raises(SystemExit) as error:
        smoke_test.main(["octo/example", pull_request_number])

    assert error.value.code == 2
    assert "positive integer" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("fetch_error", "expected_message"),
    [
        (InvalidRepositoryError("token-secret"), "Repository is invalid or unavailable."),
        (InvalidPullRequestError("token-secret"), "Pull request number is invalid or unavailable."),
        (GitHubAuthenticationError("token-secret"), "GitHub authentication failed."),
        (GitHubPermissionError("token-secret"), "GitHub access denied"),
        (GitHubRateLimitError("token-secret"), "rate limit exceeded"),
        (GitHubNetworkError("token-secret"), "network error"),
        (GitHubConfigurationError("token-secret"), "token is not configured"),
        (GitHubAPIError("token-secret"), "GitHub API request failed."),
    ],
)
def test_main_prints_only_sanitized_errors(
    monkeypatch, capsys, fetch_error, expected_message
):
    fetcher = Mock()
    fetcher.fetch_pull_request.side_effect = fetch_error
    monkeypatch.setattr(smoke_test, "GitHubPRFetcher", Mock(return_value=fetcher))

    result = smoke_test.main(["octo/example", "12"])

    error_output = capsys.readouterr().err
    assert result == 1
    assert expected_message in error_output
    assert "token-secret" not in error_output
