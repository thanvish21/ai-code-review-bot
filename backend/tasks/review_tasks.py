"""Celery task: run an AI review for a single PR and post it back to GitHub."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from backend.ai.reviewer import ReviewEngine, decide_event
from backend.config import get_settings
from backend.database import SessionLocal
from backend.github.client import GitHubAppClient, InlineComment
from backend.github.diff_parser import parse_unified_diff
from backend.models import Review, ReviewComment, ReviewStatus, Severity
from backend.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)
settings = get_settings()

_SEVERITY_EMOJI = {
    Severity.critical: "🔴",
    Severity.warning: "🟡",
    Severity.suggestion: "🔵",
}


@celery_app.task(bind=True, max_retries=2, default_retry_delay=30)
def process_review(self, review_id: int) -> dict:
    """Idempotent-ish review pipeline keyed on a persisted Review row."""
    db = SessionLocal()
    started = time.monotonic()
    try:
        review = db.get(Review, review_id)
        if review is None:
            return {"error": f"review {review_id} not found"}

        review.status = ReviewStatus.in_progress
        db.commit()

        repo = review.repository
        owner, name = repo.owner, repo.name
        client = GitHubAppClient(repo.installation_id, settings)

        pr = client.get_pull_request(owner, name, review.pr_number)
        diff_text = client.get_pull_request_diff(owner, name, review.pr_number)
        files = parse_unified_diff(diff_text)

        rule_config = repo.config.rule_categories if repo.config else None
        block_threshold = (
            repo.config.block_threshold if repo.config else Severity.critical
        )
        post_clean = repo.config.post_clean_reviews if repo.config else True

        engine = ReviewEngine(settings)
        engine_result = engine.review(
            files=files,
            pr_title=pr.get("title", ""),
            pr_description=pr.get("body") or "",
            linked_issues=_extract_linked_issues(pr.get("body") or ""),
            rule_config=rule_config,
        )
        result = engine_result.result

        # Persist findings as comments.
        crit = warn = sugg = 0
        for f in result.findings:
            db.add(
                ReviewComment(
                    review_id=review.id,
                    file_path=f.file_path,
                    line=f.line,
                    severity=f.severity,
                    category=f.category,
                    title=f.title,
                    body=f.body,
                    suggestion=f.suggestion,
                    language=_lang_for(f.file_path),
                    posted=False,
                )
            )
            if f.severity is Severity.critical:
                crit += 1
            elif f.severity is Severity.warning:
                warn += 1
            else:
                sugg += 1

        event = decide_event(result.findings, block_threshold)

        if result.findings or post_clean:
            inline = [
                InlineComment(
                    path=f.file_path,
                    line=f.line,
                    body=_format_comment(f),
                )
                for f in result.findings
            ]
            summary_body = _format_summary(result.summary, crit, warn, sugg)
            client.create_review(
                owner,
                name,
                review.pr_number,
                review.head_sha,
                summary_body,
                event,
                inline,
            )
            for c in review.comments:
                c.posted = True

            # Surface as a check run so it can gate merges.
            conclusion = "failure" if event == "REQUEST_CHANGES" else "success"
            try:
                client.post_check_run(
                    owner,
                    name,
                    review.head_sha,
                    conclusion,
                    title=f"{len(result.findings)} issue(s) found",
                    summary=result.summary[:600],
                )
            except Exception as exc:  # check runs require extra perms; non-fatal
                logger.warning("check run failed: %s", exc)

        review.status = ReviewStatus.completed
        review.decision = event
        review.summary = result.summary
        review.files_reviewed = engine_result.files_reviewed
        review.issues_found = len(result.findings)
        review.critical_count = crit
        review.warning_count = warn
        review.suggestion_count = sugg
        review.tokens_used = engine_result.tokens_used
        review.duration_seconds = round(time.monotonic() - started, 2)
        review.completed_at = datetime.now(timezone.utc)
        db.commit()

        return {
            "review_id": review.id,
            "decision": event,
            "issues": len(result.findings),
            "tokens": engine_result.tokens_used,
        }

    except Exception as exc:
        logger.exception("review %s failed", review_id)
        review = db.get(Review, review_id)
        if review is not None:
            review.status = ReviewStatus.failed
            review.error = str(exc)[:2000]
            review.duration_seconds = round(time.monotonic() - started, 2)
            db.commit()
        raise self.retry(exc=exc) from exc
    finally:
        db.close()


def _format_comment(finding) -> str:
    emoji = _SEVERITY_EMOJI.get(finding.severity, "")
    parts = [
        f"{emoji} **{finding.severity.value.upper()} · {finding.category}** — {finding.title}",
        "",
        finding.body,
    ]
    if finding.suggestion:
        # GitHub ```suggestion blocks are language-agnostic.
        parts += ["", "```suggestion", finding.suggestion.rstrip("\n"), "```"]
    parts += ["", "_🤖 Generated by AI Code Review_"]
    return "\n".join(parts)


def _format_summary(summary: str, crit: int, warn: int, sugg: int) -> str:
    badge = f"🔴 {crit} critical · 🟡 {warn} warning · 🔵 {sugg} suggestion"
    return f"## 🤖 AI Code Review\n\n{badge}\n\n{summary}"


def _extract_linked_issues(body: str) -> str:
    import re

    refs = re.findall(
        r"\b(?:close[sd]?|fixe?[sd]?|resolve[sd]?)\s+#(\d+)", body, re.IGNORECASE
    )
    return ", ".join(f"#{r}" for r in dict.fromkeys(refs)) if refs else ""


def _lang_for(path: str) -> str | None:
    from backend.ai.rules import detect_language

    return detect_language(path)
