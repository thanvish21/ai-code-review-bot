"""Pydantic schemas for API I/O and the AI review contract."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from backend.models import Severity


# --- AI review engine contract (what Claude must return) ---
class AIFinding(BaseModel):
    file_path: str
    line: int = Field(ge=0, description="Line number in the new file version")
    severity: Severity
    category: str
    title: str
    body: str
    suggestion: str | None = Field(
        default=None, description="Replacement code for the flagged line(s)"
    )


class AIFileReview(BaseModel):
    file_path: str
    language: str | None = None
    findings: list[AIFinding] = Field(default_factory=list)


class AIReviewResult(BaseModel):
    summary: str
    findings: list[AIFinding] = Field(default_factory=list)


# --- Dashboard API responses ---
class RepoConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    enabled: bool
    rule_categories: dict
    block_threshold: Severity
    post_clean_reviews: bool


class RepoConfigUpdate(BaseModel):
    enabled: bool | None = None
    rule_categories: dict | None = None
    block_threshold: Severity | None = None
    post_clean_reviews: bool | None = None


class RepoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    owner: str
    name: str
    private: bool
    default_branch: str
    created_at: datetime


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    file_path: str
    line: int
    severity: Severity
    category: str
    title: str
    body: str
    suggestion: str | None
    language: str | None
    posted: bool


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    pr_number: int
    pr_title: str
    head_sha: str
    status: str
    decision: str | None
    summary: str
    files_reviewed: int
    issues_found: int
    critical_count: int
    warning_count: int
    suggestion_count: int
    tokens_used: int
    duration_seconds: float
    created_at: datetime
    completed_at: datetime | None


class ReviewDetailOut(ReviewOut):
    comments: list[CommentOut] = Field(default_factory=list)


class WebhookLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    delivery_id: str
    event: str
    action: str | None
    repo_full_name: str | None
    signature_valid: bool
    processed: bool
    status_code: int
    detail: str | None
    created_at: datetime


class AnalyticsOut(BaseModel):
    total_reviews: int
    total_issues: int
    bugs_caught: int
    estimated_minutes_saved: int
    issues_by_severity: dict[str, int]
    issues_by_category: dict[str, int]
    issues_by_language: dict[str, int]
    avg_review_seconds: float
