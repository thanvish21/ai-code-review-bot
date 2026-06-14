"""Claude-powered review engine.

Takes parsed file diffs + PR metadata, asks Claude for structured findings via
forced tool use, validates them against the actual diff (drops findings on
non-commentable lines), and returns an AIReviewResult plus token usage.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass

from anthropic import Anthropic

from backend.ai.prompts import REVIEW_TOOL, SYSTEM_PROMPT, build_user_prompt
from backend.ai.rules import detect_language, enabled_categories
from backend.config import Settings, get_settings
from backend.github.diff_parser import FileDiff, LineType, commentable_lines
from backend.models import Severity
from backend.schemas import AIFinding, AIReviewResult


@dataclass
class ReviewEngineResult:
    result: AIReviewResult
    tokens_used: int
    files_reviewed: int
    dropped_findings: int


class ReviewEngine:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = Anthropic(api_key=self.settings.anthropic_api_key)

    def _should_skip(self, file_diff: FileDiff) -> bool:
        if file_diff.is_binary or file_diff.is_deleted:
            return True
        if any(
            fnmatch.fnmatch(file_diff.path, pat)
            for pat in self.settings.ignore_glob_list
        ):
            return True
        if file_diff.additions > self.settings.max_file_additions:
            return True
        if file_diff.additions == 0:
            return True
        return False

    def _render_files_block(self, files: list[FileDiff]) -> tuple[str, int]:
        """Render annotated diffs for the prompt. Returns (block, count)."""
        blocks: list[str] = []
        count = 0
        for fd in files:
            if self._should_skip(fd):
                continue
            if count >= self.settings.max_files_per_review:
                break
            lang = detect_language(fd.path) or "text"
            lines_out: list[str] = []
            for hunk in fd.hunks:
                lines_out.append(hunk.header)
                for ln in hunk.lines:
                    if ln.type is LineType.added:
                        lines_out.append(f"+[L{ln.new_lineno}] {ln.content}")
                    elif ln.type is LineType.removed:
                        lines_out.append(f"-       {ln.content}")
                    else:
                        lines_out.append(f" [L{ln.new_lineno}] {ln.content}")
            body = "\n".join(lines_out)
            blocks.append(
                f"<file path=\"{fd.path}\" lang={lang}>\n{body}\n</file>"
            )
            count += 1
        return "\n\n".join(blocks), count

    def review(
        self,
        *,
        files: list[FileDiff],
        pr_title: str,
        pr_description: str,
        linked_issues: str = "",
        rule_config: dict | None = None,
    ) -> ReviewEngineResult:
        cats = enabled_categories(rule_config)
        files_block, reviewed = self._render_files_block(files)

        if reviewed == 0:
            return ReviewEngineResult(
                result=AIReviewResult(
                    summary="No reviewable code changes detected.", findings=[]
                ),
                tokens_used=0,
                files_reviewed=0,
                dropped_findings=0,
            )

        user_prompt = build_user_prompt(
            pr_title=pr_title,
            pr_description=pr_description,
            linked_issues=linked_issues,
            enabled_categories=cats,
            files_block=files_block,
        )

        response = self._client.messages.create(
            model=self.settings.claude_model,
            max_tokens=self.settings.claude_max_tokens,
            system=SYSTEM_PROMPT,
            tools=[REVIEW_TOOL],
            tool_choice={"type": "tool", "name": "submit_review"},
            messages=[{"role": "user", "content": user_prompt}],
        )

        tokens = response.usage.input_tokens + response.usage.output_tokens
        payload = self._extract_tool_input(response)
        raw = AIReviewResult.model_validate(payload)

        validated, dropped = self._validate_findings(raw.findings, files, cats)
        return ReviewEngineResult(
            result=AIReviewResult(summary=raw.summary, findings=validated),
            tokens_used=tokens,
            files_reviewed=reviewed,
            dropped_findings=dropped,
        )

    @staticmethod
    def _extract_tool_input(response) -> dict:
        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == "submit_review":
                return block.input
        # Model failed to call the tool — degrade gracefully.
        return {"summary": "Review could not be completed (no structured output).", "findings": []}

    def _validate_findings(
        self,
        findings: list[AIFinding],
        files: list[FileDiff],
        cats: dict[str, bool],
    ) -> tuple[list[AIFinding], int]:
        """Drop findings on disabled categories or non-commentable lines."""
        by_path = {fd.path: fd for fd in files}
        commentable: dict[str, set[int]] = {
            fd.path: commentable_lines(fd) for fd in files
        }
        kept: list[AIFinding] = []
        dropped = 0
        for f in findings:
            if not cats.get(f.category, False):
                dropped += 1
                continue
            fd = by_path.get(f.file_path)
            if fd is None:
                dropped += 1
                continue
            if f.line not in commentable.get(f.file_path, set()):
                # snap to nearest commentable line in the same file if close
                snapped = _nearest_line(commentable[f.file_path], f.line)
                if snapped is None:
                    dropped += 1
                    continue
                f = f.model_copy(update={"line": snapped})
            kept.append(f)
        return kept, dropped


def _nearest_line(candidates: set[int], target: int, max_distance: int = 3) -> int | None:
    if not candidates:
        return None
    best = min(candidates, key=lambda c: abs(c - target))
    return best if abs(best - target) <= max_distance else None


def decide_event(
    findings: list[AIFinding], block_threshold: Severity
) -> str:
    """Map findings to a GitHub review event."""
    order = {Severity.suggestion: 0, Severity.warning: 1, Severity.critical: 2}
    threshold = order[block_threshold]
    if any(order[f.severity] >= threshold for f in findings):
        return "REQUEST_CHANGES"
    if findings:
        return "COMMENT"
    return "APPROVE"
