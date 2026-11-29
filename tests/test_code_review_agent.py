from backend.app.agents.code_review_agent import (
    ReviewFinding,
    analyze_pull_request,
    generate_markdown_report,
)


def test_analyzes_added_lines_and_redacts_secret_values():
    secret_value = "super-secret-value-123"
    pull_request = {
        "metadata": {"title": "Review changes"},
        "files": [
            {
                "filename": "src/example.py",
                "patch": (
                    f'+API_KEY = "{secret_value}"\n'
                    '+print("diagnostic")\n'
                    "+breakpoint()\n"
                    "+# TODO: remove this\n"
                    "+result = eval(user_input)\n"
                    '-print("removed old debug output")'
                ),
            }
        ],
    }

    findings = analyze_pull_request(pull_request)
    categories = {finding.category for finding in findings}

    assert categories == {
        "Potential hardcoded secret",
        "Print statement",
        "Debug statement",
        "TODO/FIXME marker",
        "Dynamic code execution",
    }
    assert all(isinstance(finding, ReviewFinding) for finding in findings)
    assert all(finding.file_name == "src/example.py" for finding in findings)
    assert secret_value not in repr(findings)


def test_clean_changed_file_has_no_findings():
    pull_request = {
        "metadata": {"title": "Clean change"},
        "files": [
            {
                "filename": "src/example.py",
                "patch": (
                    '-print("old code")\n'
                    "+def add(left, right):\n"
                    "+    return left + right"
                ),
            }
        ],
    }

    assert analyze_pull_request(pull_request) == []


def test_ignores_test_placeholder_credentials_but_keeps_real_credential_detection():
    placeholders = ("never-log-this-token", "sensitive response content")
    for placeholder in placeholders:
        pull_request = {
            "metadata": {"title": "Test placeholders"},
            "files": [
                {
                    "filename": "tests/test_example.py",
                    "patch": f'+secret = "{placeholder}"',
                }
            ],
        }
        assert analyze_pull_request(pull_request) == []

    actual_secret = "a-realistic-private-credential"
    pull_request = {
        "metadata": {"title": "Credential check"},
        "files": [
            {
                "filename": "src/config.py",
                "patch": f'+API_KEY = "{actual_secret}"',
            }
        ],
    }
    findings = analyze_pull_request(pull_request)

    assert [finding.category for finding in findings] == [
        "Potential hardcoded secret"
    ]
    assert actual_secret not in repr(findings)


def test_does_not_flag_documentation_or_guarded_cli_output_as_print_findings():
    cli_source = (
        "def main():\n"
        '    print("status")\n'
        '\n'
        'if __name__ == "__main__":\n'
        "    main()\n"
    )
    cli_patch = "\n".join(f"+{line}" for line in cli_source.splitlines())
    documentation_patch = (
        "+print('usage example')\n"
        + "+# "
        + "TO"
        + "DO: document dynamic execution\n"
        + "+value = "
        + "ev"
        + "al(input_text)"
    )
    pull_request = {
        "metadata": {"title": "CLI output"},
        "files": [
            {"filename": "README.md", "patch": documentation_patch},
            {"filename": "smoke_test.py", "patch": cli_patch},
        ],
    }

    assert analyze_pull_request(pull_request) == []


def test_still_flags_prints_in_regular_source_files():
    print_call = "pri" + "nt" + '("debug")'
    pull_request = {
        "metadata": {"title": "Unexpected output"},
        "files": [
            {
                "filename": "src/service.py",
                "patch": f"+{print_call}",
            }
        ],
    }

    findings = analyze_pull_request(pull_request)

    assert [finding.category for finding in findings] == ["Print statement"]


def test_checks_python_syntax_when_source_content_is_available():
    pull_request = {
        "metadata": {"title": "Broken source"},
        "files": [
            {
                "filename": "src/broken.py",
                "patch": None,
                "content": "def broken(:\n    return 1\n",
            }
        ],
    }

    findings = analyze_pull_request(pull_request)

    assert len(findings) == 1
    assert findings[0].category == "Python syntax error"
    assert findings[0].severity == "HIGH"


def test_rejects_malformed_pull_request_data():
    malformed_inputs = [
        None,
        {},
        {"metadata": [], "files": []},
        {"metadata": {}, "files": {}},
        {"metadata": {}, "files": ["not a file mapping"]},
        {"metadata": {}, "files": [{"filename": "x.py", "patch": 123}]},
    ]

    for malformed in malformed_inputs:
        try:
            analyze_pull_request(malformed)
        except (TypeError, ValueError):
            continue
        raise AssertionError(f"Expected malformed input to be rejected: {type(malformed)}")


def test_generates_markdown_report_without_exposing_secret_value():
    secret_value = "secret-that-must-not-be-in-report"
    pull_request = {
        "metadata": {"title": "New feature"},
        "files": [
            {
                "filename": "src/config.py",
                "patch": f'+PASSWORD = "{secret_value}"',
            }
        ],
    }

    report = generate_markdown_report(pull_request)

    assert "# Code review: New feature" in report
    assert "Potential hardcoded secret" in report
    assert "HIGH" in report
    assert secret_value not in report


def test_markdown_report_for_clean_pull_request_is_readable():
    pull_request = {
        "metadata": {"title": "Clean update"},
        "files": [{"filename": "README.md", "patch": "+Updated docs."}],
    }

    report = generate_markdown_report(pull_request)

    assert "No findings detected" in report
