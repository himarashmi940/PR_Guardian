import argparse
import sys
from collections.abc import Sequence

from . import (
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


def _positive_pull_request_number(value: str) -> int:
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


def _create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch and display read-only GitHub pull request information."
    )
    parser.add_argument("repository", help="GitHub repository in owner/repository format")
    parser.add_argument("pull_request_number", type=_positive_pull_request_number)
    return parser


def _safe_error_message(error: PRFetcherError) -> str:
    if isinstance(error, GitHubConfigurationError):
        return "GitHub token is not configured."
    if isinstance(error, GitHubAuthenticationError):
        return "GitHub authentication failed."
    if isinstance(error, GitHubPermissionError):
        return "GitHub access denied; check the token's read permissions."
    if isinstance(error, GitHubRateLimitError):
        return "GitHub API rate limit exceeded; try again later."
    if isinstance(error, GitHubNetworkError):
        return "A network error prevented the GitHub request."
    if isinstance(error, InvalidRepositoryError):
        return "Repository is invalid or unavailable."
    if isinstance(error, InvalidPullRequestError):
        return "Pull request number is invalid or unavailable."
    if isinstance(error, GitHubAPIError):
        return "The GitHub API request failed."
    return "Unable to fetch the pull request."


def main(argv: Sequence[str] | None = None) -> int:
    args = _create_parser().parse_args(argv)
    try:
        pull_request = GitHubPRFetcher().fetch_pull_request(
            args.repository,
            args.pull_request_number,
        )
    except PRFetcherError as error:
        print(f"Error: {_safe_error_message(error)}", file=sys.stderr)
        return 1

    metadata = pull_request["metadata"]
    files = pull_request["files"]
    print(f"Title: {metadata['title']}")
    print(f"State: {metadata['state']}")
    print(f"Author: {metadata['author']}")
    print(f"Base branch: {metadata['base_branch']}")
    print(f"Head branch: {metadata['head_branch']}")
    print(f"Changed-file count: {metadata['changed_files']}")
    print("Changed filenames:")
    for changed_file in files:
        print(f"- {changed_file['filename']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
