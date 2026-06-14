"""Aggregate analytics across reviews and comments."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Review, ReviewComment, ReviewStatus, Severity
from backend.schemas import AnalyticsOut

# Rough heuristic: each issue surfaced by the bot saves ~6 minutes of human
# review/triage time. Tunable; used purely for the "time saved" dashboard metric.
MINUTES_SAVED_PER_ISSUE = 6
BUG_CATEGORIES = {"bug", "null_safety", "concurrency"}

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsOut)
def analytics(
    repo_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    review_filter = [Review.status == ReviewStatus.completed]
    if repo_id is not None:
        review_filter.append(Review.repository_id == repo_id)

    total_reviews = db.scalar(
        select(func.count()).select_from(Review).where(*review_filter)
    ) or 0

    total_issues = db.scalar(
        select(func.coalesce(func.sum(Review.issues_found), 0)).where(*review_filter)
    ) or 0

    avg_seconds = db.scalar(
        select(func.coalesce(func.avg(Review.duration_seconds), 0.0)).where(
            *review_filter
        )
    ) or 0.0

    # Join comments to reviews to apply the same repo filter.
    comment_join = select(ReviewComment).join(Review, ReviewComment.review_id == Review.id)
    if repo_id is not None:
        comment_join = comment_join.where(Review.repository_id == repo_id)

    by_severity: dict[str, int] = {s.value: 0 for s in Severity}
    by_category: dict[str, int] = {}
    by_language: dict[str, int] = {}
    bugs_caught = 0

    for comment in db.scalars(comment_join).all():
        by_severity[comment.severity.value] = by_severity.get(comment.severity.value, 0) + 1
        by_category[comment.category] = by_category.get(comment.category, 0) + 1
        lang = comment.language or "other"
        by_language[lang] = by_language.get(lang, 0) + 1
        if comment.category in BUG_CATEGORIES:
            bugs_caught += 1

    return AnalyticsOut(
        total_reviews=int(total_reviews),
        total_issues=int(total_issues),
        bugs_caught=bugs_caught,
        estimated_minutes_saved=int(total_issues) * MINUTES_SAVED_PER_ISSUE,
        issues_by_severity=by_severity,
        issues_by_category=dict(
            sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
        ),
        issues_by_language=dict(
            sorted(by_language.items(), key=lambda kv: kv[1], reverse=True)
        ),
        avg_review_seconds=round(float(avg_seconds), 2),
    )
