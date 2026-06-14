"""Prompt construction for the Claude review engine."""

from __future__ import annotations

from backend.ai.rules import LANGUAGE_HINTS, RULE_CATEGORIES

SYSTEM_PROMPT = """\
You are a senior staff software engineer performing a rigorous, security-aware \
code review on a GitHub pull request. You review only the changed lines but use \
surrounding context to judge correctness.

Be precise and high-signal. Report a finding ONLY when you are confident a real \
problem exists. Do not invent issues to seem thorough. Prefer fewer, correct \
findings over many speculative ones. Never comment purely on formatting unless \
the `style` category is enabled.

For every finding:
- Point to an exact line number that exists in the NEW version of the file.
- Choose the most specific category.
- Assign severity:
    critical  — bugs that break functionality, security vulnerabilities, data
                loss, or hardcoded secrets. These should block the merge.
    warning   — likely bugs, missing error handling, performance problems.
    suggestion — improvements, edge cases, maintainability.
- When a concrete fix exists, provide `suggestion` containing ONLY the corrected
  replacement code for that line/region (no diff markers, no prose).

You MUST respond by calling the `submit_review` tool exactly once.
"""


def build_user_prompt(
    *,
    pr_title: str,
    pr_description: str,
    linked_issues: str,
    enabled_categories: dict[str, bool],
    files_block: str,
) -> str:
    active = [c for c, on in enabled_categories.items() if on]
    cat_lines = "\n".join(f"- {c}: {RULE_CATEGORIES[c]}" for c in active)

    langs = {ln for ln in _languages_in(files_block) if ln in LANGUAGE_HINTS}
    hint_block = ""
    if langs:
        hints = "\n".join(f"### {lang}\n{LANGUAGE_HINTS[lang]}" for lang in sorted(langs))
        hint_block = f"\n\nLanguage-specific checks:\n{hints}"

    return f"""\
## Pull request
Title: {pr_title}

Description:
{pr_description or "(no description provided)"}

Linked issues:
{linked_issues or "(none)"}

## Enabled review categories
{cat_lines}{hint_block}

## Changed files
Each file shows its unified diff. Lines are annotated `[Lnnn]` with their line
number in the NEW file. Only those annotated lines are commentable.

{files_block}

Review the changes now and call `submit_review`.
"""


def _languages_in(files_block: str) -> list[str]:
    found = []
    for token in ("python", "typescript", "javascript", "go", "java"):
        if f"lang={token}" in files_block:
            found.append(token)
    return found


# Tool schema forcing structured output from Claude.
REVIEW_TOOL = {
    "name": "submit_review",
    "description": "Submit the structured code review findings and a summary.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {
                "type": "string",
                "description": (
                    "A concise Markdown overview of the PR's quality, the most "
                    "important issues, and an overall recommendation."
                ),
            },
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string"},
                        "line": {
                            "type": "integer",
                            "description": "Line number in the NEW file version.",
                        },
                        "severity": {
                            "type": "string",
                            "enum": ["critical", "warning", "suggestion"],
                        },
                        "category": {
                            "type": "string",
                            "enum": list(RULE_CATEGORIES.keys()),
                        },
                        "title": {"type": "string"},
                        "body": {
                            "type": "string",
                            "description": "Markdown explanation of the issue and impact.",
                        },
                        "suggestion": {
                            "type": "string",
                            "description": "Corrected replacement code only, or omit.",
                        },
                    },
                    "required": [
                        "file_path",
                        "line",
                        "severity",
                        "category",
                        "title",
                        "body",
                    ],
                },
            },
        },
        "required": ["summary", "findings"],
    },
}
