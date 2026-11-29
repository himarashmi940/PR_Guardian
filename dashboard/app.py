import streamlit as st

from backend.app.workflows.pr_review_workflow import run_pr_review
from dashboard.components import Finding, parse_review_report

st.set_page_config(
    page_title="PR Guardian",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        color-scheme: dark;
        --pg-bg: #07111f;
        --pg-panel: #0e1a2c;
        --pg-border: #334b69;
        --pg-bright: #F8FAFC;
        --pg-text: #E2E8F0;
        --pg-secondary: #CBD5E1;
        --pg-fix: #93C5FD;
        --pg-blue: #60A5FA;
        --text-color: var(--pg-text);
        --secondary-background-color: var(--pg-panel);
        --background-color: var(--pg-bg);
        --primary-color: var(--pg-blue);
    }
    .stApp {
        background: var(--pg-bg);
        color: var(--pg-text) !important;
    }
    [data-testid="stHeader"] {
        background: var(--pg-bg) !important;
        border-bottom: 1px solid var(--pg-border);
    }
    [data-testid="stHeader"] button {
        color: var(--pg-text) !important;
        background: transparent !important;
    }
    [data-testid="stHeader"] button:hover {
        color: var(--pg-bright) !important;
        background: #13253b !important;
    }
    [data-testid="stHeader"] button:focus-visible {
        outline: 2px solid var(--pg-fix);
        outline-offset: 2px;
    }
    [data-testid="stTooltipContent"],
    [data-testid="stTooltipContent"] p {
        color: var(--pg-text) !important;
        background: var(--pg-panel);
        border-color: var(--pg-border);
    }
    [data-testid="stSidebar"] {
        background: #0a1627;
        border-right: 1px solid var(--pg-border);
        color: var(--pg-text) !important;
    }
    .block-container {
        max-width: 1280px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }
    main h1, main h2, main h3, main h4,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: var(--pg-bright) !important;
        letter-spacing: -0.025em;
    }
    main [data-testid="stMarkdownContainer"] p,
    main [data-testid="stMarkdownContainer"] li {
        color: var(--pg-text) !important;
    }
    main [data-testid="stMarkdownContainer"] strong {
        color: var(--pg-bright) !important;
    }
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p,
    [data-testid="stTooltipHoverTarget"] {
        color: var(--pg-secondary) !important;
    }
    a, a:visited { color: var(--pg-blue) !important; }
    a:hover, a:focus-visible { color: var(--pg-fix) !important; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
        color: var(--pg-bright) !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label,
    [data-testid="stSidebar"] [role="radiogroup"] label p,
    [data-testid="stSidebar"] [role="radiogroup"] label span {
        color: var(--pg-text) !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: #13253b;
        border-radius: 8px;
    }
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stTextInput"] label,
    [data-testid="stNumberInput"] label {
        color: var(--pg-bright) !important;
    }
    [data-testid="stTextInput"] input,
    [data-testid="stNumberInput"] input {
        color: #0f172a !important;
        background-color: #F8FAFC !important;
        border-color: #64748b !important;
        caret-color: #0f172a;
    }
    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stNumberInput"] input::placeholder {
        color: #475569 !important;
        opacity: 1;
    }
    [data-testid="stTextInput"] input:focus,
    [data-testid="stNumberInput"] input:focus {
        border-color: var(--pg-blue) !important;
        box-shadow: 0 0 0 1px var(--pg-blue);
    }
    [data-testid="stMetric"] {
        background: var(--pg-panel);
        border: 1px solid var(--pg-border);
        border-radius: 12px;
        padding: 1rem 1.1rem;
    }
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p {
        color: var(--pg-secondary) !important;
    }
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] div {
        color: var(--pg-bright) !important;
    }
    [data-testid="stCode"] pre,
    [data-testid="stCode"] code {
        color: var(--pg-text) !important;
        background: #0a1627 !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: var(--pg-panel);
        border-color: var(--pg-border) !important;
        border-radius: 12px;
    }
    .pg-eyebrow {
        color: var(--pg-blue);
        font-size: .75rem;
        font-weight: 700;
        letter-spacing: .14em;
        text-transform: uppercase;
        margin-bottom: .35rem;
    }
    .pg-readonly {
        border: 1px solid #24446a;
        background: #10233a;
        border-radius: 10px;
        color: var(--pg-text);
        padding: .8rem .9rem;
        font-size: .85rem;
        line-height: 1.45;
    }
    .pg-readonly strong { color: var(--pg-bright); }
    .pg-fix-label {
        color: var(--pg-fix);
        font-size: .85rem;
        font-weight: 650;
        margin-top: .6rem;
    }
    .stButton > button[kind="primary"],
    [data-testid="stFormSubmitButton"] button {
        background: #2879d0;
        border: 1px solid #4598ef;
        border-radius: 9px;
        min-height: 2.8rem;
        font-weight: 700;
        color: var(--pg-bright) !important;
    }
    .stButton > button[kind="primary"]:hover,
    [data-testid="stFormSubmitButton"] button:hover {
        background: #348ce8;
        border-color: #75b7ff;
        color: #ffffff !important;
    }
    .stButton > button[kind="primary"]:focus-visible,
    [data-testid="stFormSubmitButton"] button:focus-visible,
    [data-testid="stDownloadButton"] button:focus-visible {
        outline: 2px solid var(--pg-fix);
        outline-offset: 2px;
    }
    [data-testid="stDownloadButton"] button {
        background: #13243a !important;
        border: 1px solid #45617f !important;
        color: var(--pg-bright) !important;
    }
    [data-testid="stDownloadButton"] button:hover {
        background: #1b3c61 !important;
        border-color: var(--pg-blue) !important;
        color: #ffffff !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _render_sidebar() -> str:
    with st.sidebar:
        st.markdown("## ◈ PR Guardian")
        st.caption("AUTOMATED PULL REQUEST REVIEW")
        page = st.radio(
            "Navigation",
            ("Dashboard", "Review Pull Request", "About"),
            label_visibility="collapsed",
        )
        st.markdown(
            '<div class="pg-readonly"><strong>READ-ONLY</strong><br>'
            "Reviews never modify, comment on, push to, or merge a pull request."
            "</div>",
            unsafe_allow_html=True,
        )
    return page


def _render_header() -> None:
    st.markdown('<div class="pg-eyebrow">Developer review workspace</div>', unsafe_allow_html=True)
    st.title("PR Guardian")
    st.markdown(
        "Automated GitHub Pull Request Review · "
        "Fast, focused static analysis for every change."
    )


def _render_finding(finding: Finding) -> None:
    with st.container():
        st.code(finding.file_name, language=None)
        st.markdown(f"**{finding.category}**")
        st.write(finding.explanation)
        st.markdown(
            '<div class="pg-fix-label">Suggested fix</div>',
            unsafe_allow_html=True,
        )
        st.write(finding.suggested_fix)


def _render_review(report_text: str, pull_request_number: int) -> None:
    report = parse_review_report(report_text)
    if report.status != "Complete":
        st.error(report.error_message or "The review could not be completed.")
        return

    st.success("Review completed.")
    info_columns = st.columns(2)
    info_columns[0].metric("Pull request", report.title or "Untitled")
    info_columns[1].metric("Author", report.author or "Unknown")
    branch_columns = st.columns(2)
    branch_columns[0].metric("Source branch", report.source_branch or "Unknown")
    branch_columns[1].metric("Target branch", report.target_branch or "Unknown")
    st.metric("Changed files", report.changed_file_count or 0)

    st.subheader("Review findings")
    for severity in ("HIGH", "MEDIUM", "LOW"):
        severity_findings = [
            finding for finding in report.findings if finding.severity == severity
        ]
        st.markdown(f"### {severity}")
        if not severity_findings:
            st.caption(f"No {severity.lower()} severity findings.")
            continue
        for finding in severity_findings:
            with st.container(border=True):
                _render_finding(finding)

    st.download_button(
        "Download Markdown report",
        data=report_text,
        file_name=f"pr-guardian-pr-{pull_request_number}-review.md",
        mime="text/markdown",
        use_container_width=True,
    )


def _render_review_form() -> None:
    with st.form("review_pr_form", border=False):
        repository_column, number_column = st.columns([3, 1])
        repository = repository_column.text_input(
            "GitHub repository",
            value="himarashmi940/PR_Guardian",
            help="Enter the repository as owner/repository.",
        )
        pull_request_number = number_column.number_input(
            "Pull request number",
            min_value=1,
            value=1,
            step=1,
        )
        submitted = st.form_submit_button(
            "Review PR",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        with st.spinner("Fetching pull request and analyzing changes..."):
            report_text = run_pr_review(repository, int(pull_request_number))
        st.session_state["pr_guardian_report"] = report_text
        st.session_state["pr_guardian_pr_number"] = int(pull_request_number)

    report_text = st.session_state.get("pr_guardian_report")
    if report_text:
        st.divider()
        _render_review(
            report_text,
            st.session_state.get("pr_guardian_pr_number", 1),
        )


def _render_about() -> None:
    st.title("About PR Guardian")
    st.markdown(
        """
        PR Guardian fetches pull request metadata and diffs, then applies
        lightweight static checks for common review issues.

        **Safety by design**
        - GitHub access is read-only; the dashboard never comments, pushes,
          changes files, or merges pull requests.
        - PR diffs are treated as untrusted input. Their code is inspected,
          never executed, and embedded instructions are not followed.
        - Findings are heuristic and should be confirmed by a human reviewer.
        """
    )


def main() -> None:
    page = _render_sidebar()
    if page == "About":
        _render_about()
        return

    _render_header()
    if page == "Dashboard":
        st.markdown(
            "Review a pull request using the existing read-only fetch and "
            "static-analysis workflow."
        )
    else:
        st.subheader("Review a pull request")

    _render_review_form()


if __name__ == "__main__":
    main()