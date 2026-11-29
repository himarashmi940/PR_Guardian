import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from github import Auth, Github, GithubException
from github.GithubException import RateLimitExceededException
from requests.exceptions import RequestException

_PROJECT_ROOT = Path(__file__).resolve().parents[3]

class PRFetcherError(Exception):
    """Base exception for pull request fetch failures."""


class GitHubConfigurationError(PRFetcherError):
    """Raised when the GitHub token is not configured."""


class InvalidRepositoryError(PRFetcherError):
    """Raised when the repository name is invalid or inaccessible."""


class InvalidPullRequestError(PRFetcherError):
    """Raised when the pull request number is invalid or unavailable."""


class GitHubPermissionError(PRFetcherError):
    """Raised when GitHub rejects the request for permission reasons."""


class GitHubAuthenticationError(PRFetcherError):
    """Raised when GitHub rejects the configured credentials."""


class GitHubAPIError(PRFetcherError):
    """Raised when GitHub cannot complete the API request."""


class GitHubRateLimitError(PRFetcherError):
    """Raised when GitHub enforces an API rate limit."""


class GitHubNetworkError(PRFetcherError):
    """Raised when a GitHub request fails at the transport layer."""


def _isoformat(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _raise_api_error(
    error: GithubException,
    not_found_error: type[PRFetcherError],
) -> None:
    status = getattr(error, "status", None)
    if isinstance(error, RateLimitExceededException) or status == 429:
        raise GitHubRateLimitError("The GitHub API rate limit has been exceeded.") from None
    if status == 401:
        raise GitHubAuthenticationError(
            "GitHub rejected the configured credentials."
        ) from None
    if status == 403:
        raise GitHubPermissionError(
            "The GitHub token does not have permission to read this pull request."
        ) from None
    if status == 404:
        raise not_found_error(
            "The requested repository or pull request was not found."
        ) from None
    raise GitHubAPIError("The GitHub API request failed.") from None


class GitHubPRFetcher:
    """Fetch pull request metadata and changed-file patches using read-only API calls."""

    def __init__(self, github_client: Github | None = None) -> None:
        if github_client is not None:
            self._github = github_client
            return

        load_dotenv(dotenv_path=_PROJECT_ROOT / ".env")
        token = os.getenv("GITHUB_TOKEN")
        if not token:
            raise GitHubConfigurationError(
                "GITHUB_TOKEN is not configured in the environment or local .env file."
            )
        self._github = Github(auth=Auth.Token(token), retry=0)

    def fetch_pull_request(self, repository: str, pr_number: int) -> dict[str, Any]:
        if (
            not isinstance(repository, str)
            or re.fullmatch(r"[^/\s]+/[^/\s]+", repository) is None
        ):
            raise InvalidRepositoryError(
                "Repository must be provided in 'owner/repo' format."
            )
        if isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number < 1:
            raise InvalidPullRequestError("Pull request number must be a positive integer.")

        try:
            repo = self._github.get_repo(repository)
        except GithubException as error:
            _raise_api_error(error, InvalidRepositoryError)
        except RequestException:
            raise GitHubNetworkError("The GitHub network request failed.") from None

        try:
            pull = repo.get_pull(pr_number)
        except GithubException as error:
            _raise_api_error(error, InvalidPullRequestError)
        except RequestException:
            raise GitHubNetworkError("The GitHub network request failed.") from None

        try:
            files = [
                {
                    "filename": changed_file.filename,
                    "status": changed_file.status,
                    "additions": changed_file.additions,
                    "deletions": changed_file.deletions,
                    "changes": changed_file.changes,
                    "patch": changed_file.patch,
                }
                for changed_file in pull.get_files()
            ]
        except GithubException as error:
            _raise_api_error(error, GitHubAPIError)
        except RequestException:
            raise GitHubNetworkError("The GitHub network request failed.") from None

        try:
            return {
                "metadata": {
                    "number": pull.number,
                    "title": pull.title,
                    "state": pull.state,
                    "body": pull.body,
                    "author": pull.user.login,
                    "url": pull.html_url,
                    "created_at": _isoformat(pull.created_at),
                    "updated_at": _isoformat(pull.updated_at),
                    "base_branch": pull.base.ref,
                    "head_branch": pull.head.ref,
                    "additions": pull.additions,
                    "deletions": pull.deletions,
                    "changed_files": pull.changed_files,
                },
                "files": files,
            }
        except GithubException as error:
            _raise_api_error(error, GitHubAPIError)
        except RequestException:
            raise GitHubNetworkError("The GitHub network request failed.") from None
