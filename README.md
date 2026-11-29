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

## Static PR code review

The initial code-review module consumes the fetcher's returned pull-request
mapping and produces structured findings plus a Markdown report:

```python
from backend.app.agents.code_review_agent import (
    analyze_pull_request,
    generate_markdown_report,
)
from backend.app.github import GitHubPRFetcher

pull_request = GitHubPRFetcher().fetch_pull_request("owner/repository", 42)
findings = analyze_pull_request(pull_request)
markdown_report = generate_markdown_report(pull_request)
```

These are heuristic static checks for likely hardcoded credentials, debugging
or print statements, TODO/FIXME markers, `eval()`/`exec()`, and Python syntax
errors when a changed-file mapping includes optional full `content`. The
fetcher supplies diffs, so pattern checks scan added diff lines; deleted lines
are ignored. This module does not execute PR code, follow instructions in PR
content, or interact with GitHub to post comments, push changes, or merge.
Findings are not a substitute for human review, and static checks can produce
false positives or miss issues.

## End-to-end PR review workflow

Run the complete read-only workflow from the project root:

```powershell
.\.venv\Scripts\python.exe -m backend.app.workflows.pr_review_workflow owner/repository 42
```

The callable workflow is also available to Python code:

```python
from backend.app.workflows.pr_review_workflow import run_pr_review

markdown_report = run_pr_review("owner/repository", 42)
print(markdown_report)
```

The workflow fetches PR data and passes it to the static review module. It
reports the PR title, author, source and target branches, changed-file count,
and findings. Fetch failures are reported with sanitized messages. It does
not execute PR code or write comments, push changes, or merge pull requests.

## Streamlit dashboard

Install the project dependencies, then launch the dashboard from the project
root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Enter a repository and pull request number, then select **Review PR**. The
dashboard calls the existing workflow, displays findings by severity, and
offers the generated Markdown report for download. It is read-only and does
not execute pull request code.
