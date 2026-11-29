# PR Guardian

## GitHub pull request fetcher

The first backend milestone reads pull request metadata and changed-file patches
from GitHub. It only makes read requests; it does not modify repositories,
pull requests, or comments.

Run the read-only CLI smoke test from the project root:

```powershell
.\.venv\Scripts\python.exe -m backend.app.github.smoke_test owner/repository 42
```

Replace `owner/repository` and `42` with the target repository and pull request
number.

### Configure a read-only token

Copy `.env.example` to `.env` in the project root and set `GITHUB_TOKEN`.
Use a fine-grained personal access token limited to the required repository
with **Pull requests: Read-only** permission. Repository metadata is also
needed and is included as a read-only permission by GitHub. Do not grant write
permissions. Keep `.env` local; it is excluded from version control.

### Use

From the project root:

```python
from backend.app.github import GitHubPRFetcher, PRFetcherError

try:
    pull_request = GitHubPRFetcher().fetch_pull_request("owner/repository", 42)
except PRFetcherError as error:
    print(f"Could not fetch pull request: {error}")
else:
    print(pull_request["metadata"])
    print(pull_request["files"])
```

The result contains a `metadata` object and a `files` list. Each file includes
its name, change status, additions, deletions, change count, and patch (which
may be `None` when GitHub does not provide a patch). Errors are sanitized and
do not include GitHub response bodies or credentials. Rate limits and network
transport failures have separate sanitized errors; the fetcher does not add
automatic retries. GitHub may return `404` for private repositories or pull
requests the token cannot access, so verify the token's repository access if
an item appears not to exist.
