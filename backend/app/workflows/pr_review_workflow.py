import argparse
from collections.abc import Mapping, Sequence

from backend.app.agents.code_review_agent import generate_markdown_report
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
    PRFetcherError,
)


def _safe_fetch_error(error: PRFetcherError) -> str:
    if isinstance(error, GitHubConfigurationError):
        return "GitHub credentials are not configured."
    if isinstance(error, GitHubAuthenticationError):
        return "GitHub authentication failed."
    if isinstance(error, GitHubPermissionError):
        return "GitHub denied read access to this pull request."
    if isinstance(error, GitHubRateLimitError):
        return "GitHub API rate limit exceeded; try again later."
    if isinstance(error, GitHubNetworkError):
        return "A network error prevented the GitHub request."
    if isinstance(error, InvalidRepositoryError):
        return "The repository is invalid or unavailable."
    if isinstance(error, InvalidPullRequestError):
        return "The pull request number is invalid or unavailable."
    if isinstance(error, GitHubAPIError):
        return "The GitHub API request failed."
    return "The pull request could not be fetched."


def _error_report(message: str) -> str:
    return f"# PR Review Report\n\n**Status:** Not completed\n\n{message}"


def _inline_code(value: str) -> str:
    single_line = " ".join(value.splitlines()).replace("`", "&#96;")
    return f"`{single_line}`"


def _build_review(repository: object, pr_number: object) -> tuple[bool, str]:
    if not isinstance(repository, str) or not repository.strip():
        return False, _error_report("Provide a repository in owner/repository format.")
    if (
        isinstance(pr_number, bool)
        or not isinstance(pr_number, int)
        or pr_number < 1
    ):
        return False, _error_report("Pull request number must be a positive integer.")

    try:
        pull_request = GitHubPRFetcher().fetch_pull_request(repository, pr_number)
    except PRFetcherError as error:
        return False, _error_report(_safe_fetch_error(error))

    try:
        if not isinstance(pull_request, Mapping):
            raise TypeError
        metadata = pull_request.get("metadata")
        if not isinstance(metadata, Mapping):
            raise TypeError

        title = metadata.get("title")
        author = metadata.get("author")
        source_branch = metadata.get("head_branch")
        target_branch = metadata.get("base_branch")
        changed_file_count = metadata.get("changed_files")
        if not all(
            isinstance(value, str)
            for value in (title, author, source_branch, target_branch)
        ):
            raise TypeError
        if (
            isinstance(changed_file_count, bool)
            or not isinstance(changed_file_count, int)
            or changed_file_count < 0
        ):
            raise TypeError

        analysis_report = generate_markdown_report(pull_request)
        _, separator, findings_section = analysis_report.partition("\n## Findings\n")
        if not separator:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return False, _error_report("Fetched pull request data was malformed.")

    report = [
        "# PR Review Report",
        "",
        "**Status:** Complete",
        f"**Title:** {_inline_code(title)}",
        f"**Author:** {_inline_code(author)}",
        f"**Source branch:** {_inline_code(source_branch)}",
        f"**Target branch:** {_inline_code(target_branch)}",
        f"**Changed-file count:** {changed_file_count}",
        "",
        "## Review findings",
        "",
        findings_section.strip(),
    ]
    return True, "\n".join(report)


def run_pr_review(repository: str, pr_number: int) -> str:
    """Fetch a pull request and return its complete Markdown review report."""
    return _build_review(repository, pr_number)[1]


def _positive_integer(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "pull request number must be a positive integer"
        ) from error
    if number < 1:
        raise argparse.ArgumentTypeError(
            "pull request number must be a positive integer"
        )
    return number


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and statically review a GitHub pull request."
    )
    parser.add_argument("repository", help="Repository in owner/repository format")
    parser.add_argument("pull_request_number", type=_positive_integer)
    args = parser.parse_args(argv)

    succeeded, report = _build_review(args.repository, args.pull_request_number)
    print(report)
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
