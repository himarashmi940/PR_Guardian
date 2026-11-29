from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from github import GithubException
from github.GithubException import RateLimitExceededException
from requests.exceptions import ConnectionError, Timeout

from backend.app.github import (
    GitHubAPIError,
    GitHubAuthenticationError,
    GitHubConfigurationError,
    GitHubNetworkError,
    GitHubPermissionError,
    GitHubPRFetcher,
    GitHubRateLimitError,
    InvalidPullRequestError,
    InvalidRepositoryError,
    pr_fetcher,
)


@pytest.fixture
def pull_request():
    return SimpleNamespace(
        number=12,
        title="Improve validation",
        state="open",
        body="Add validation to the endpoint.",
        user=SimpleNamespace(login="octocat"),
        html_url="https://github.com/octo/example/pull/12",
        created_at=datetime(2025, 1, 1, tzinfo=UTC),
        updated_at=datetime(2025, 1, 2, tzinfo=UTC),
        base=SimpleNamespace(ref="main"),
        head=SimpleNamespace(ref="feature/validation"),
        additions=8,
        deletions=2,
        changed_files=1,
        get_files=Mock(
            return_value=[
                SimpleNamespace(
                    filename="src/validation.py",
                    status="modified",
                    additions=8,
                    deletions=2,
                    changes=10,
                    patch="@@ -1 +1,8 @@\n+validate()",
                )
            ]
        ),
    )


@pytest.fixture
def github_client(pull_request):
    client = Mock()
    client.get_repo.return_value.get_pull.return_value = pull_request
    return client


def test_fetches_pull_request_metadata_files_and_diffs(github_client):
    result = GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    assert result["metadata"]["number"] == 12
    assert result["metadata"]["author"] == "octocat"
    assert result["metadata"]["base_branch"] == "main"
    assert result["metadata"]["created_at"] == "2025-01-01T00:00:00+00:00"
    assert result["files"] == [
        {
            "filename": "src/validation.py",
            "status": "modified",
            "additions": 8,
            "deletions": 2,
            "changes": 10,
            "patch": "@@ -1 +1,8 @@\n+validate()",
        }
    ]
    github_client.get_repo.assert_called_once_with("octo/example")
    github_client.get_repo.return_value.get_pull.assert_called_once_with(12)


@pytest.mark.parametrize("repository", ["", "octo", "/example", "octo/", "octo/example/extra", "octo /example"])
def test_rejects_invalid_repository_names(github_client, repository):
    fetcher = GitHubPRFetcher(github_client)

    with pytest.raises(InvalidRepositoryError):
        fetcher.fetch_pull_request(repository, 12)

    github_client.get_repo.assert_not_called()


@pytest.mark.parametrize("number", [0, -1, True, "12", 1.5])
def test_rejects_invalid_pull_request_numbers(github_client, number):
    fetcher = GitHubPRFetcher(github_client)

    with pytest.raises(InvalidPullRequestError):
        fetcher.fetch_pull_request("octo/example", number)

    github_client.get_repo.assert_not_called()


@pytest.mark.parametrize(
    ("status", "expected_error"),
    [
        (401, GitHubAuthenticationError),
        (403, GitHubPermissionError),
        (422, GitHubAPIError),
    ],
)
def test_sanitizes_github_api_errors(github_client, status, expected_error):
    secret = "never-log-this-token"
    github_client.get_repo.side_effect = GithubException(
        status, {"message": secret}, {}
    )

    with pytest.raises(expected_error) as error:
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    assert secret not in str(error.value)


def test_maps_rate_limit_exception(github_client):
    secret = "never-log-this-token"
    github_client.get_repo.side_effect = RateLimitExceededException(
        403, {"message": secret}, {}
    )

    with pytest.raises(GitHubRateLimitError) as error:
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    assert secret not in str(error.value)


def test_maps_http_429_to_rate_limit_error(github_client):
    github_client.get_repo.side_effect = GithubException(
        429, {"message": "Too many requests"}, {}
    )

    with pytest.raises(GitHubRateLimitError):
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)


@pytest.mark.parametrize("network_error", [ConnectionError, Timeout])
def test_sanitizes_network_failures(github_client, network_error):
    secret = "never-log-this-token"
    github_client.get_repo.side_effect = network_error(secret)

    with pytest.raises(GitHubNetworkError) as error:
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    assert secret not in str(error.value)


def test_handles_failure_while_retrieving_changed_files(github_client, pull_request):
    secret = "sensitive response content"
    pull_request.get_files.side_effect = GithubException(
        500, {"message": secret}, {}
    )

    with pytest.raises(GitHubAPIError) as error:
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    assert secret not in str(error.value)


def test_maps_missing_repository_and_pull_request(github_client):
    github_client.get_repo.side_effect = GithubException(404, {"message": "Not Found"}, {})
    with pytest.raises(InvalidRepositoryError):
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)

    github_client.get_repo.side_effect = None
    github_client.get_repo.return_value.get_pull.side_effect = GithubException(
        404, {"message": "Not Found"}, {}
    )
    with pytest.raises(InvalidPullRequestError):
        GitHubPRFetcher(github_client).fetch_pull_request("octo/example", 12)


def test_requires_token_when_creating_client(monkeypatch):
    monkeypatch.setattr(pr_fetcher, "load_dotenv", lambda **kwargs: False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    with pytest.raises(GitHubConfigurationError) as error:
        GitHubPRFetcher()

    assert "GITHUB_TOKEN" in str(error.value)


def test_loads_project_root_env_from_another_working_directory(
    monkeypatch, tmp_path: Path
):
    project_root = tmp_path / "project"
    package_dir = project_root / "backend" / "app" / "github"
    package_dir.mkdir(parents=True)
    (project_root / ".env").write_text("GITHUB_TOKEN=test-token\n", encoding="utf-8")
    other_directory = tmp_path / "elsewhere"
    other_directory.mkdir()

    github_constructor = Mock(return_value=Mock())
    monkeypatch.setattr(pr_fetcher, "_PROJECT_ROOT", project_root)
    monkeypatch.setattr(pr_fetcher, "Github", github_constructor)
    monkeypatch.setattr(pr_fetcher, "Auth", SimpleNamespace(Token=lambda token: token))
    monkeypatch.chdir(other_directory)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    GitHubPRFetcher()

    github_constructor.assert_called_once_with(auth="test-token", retry=0)
