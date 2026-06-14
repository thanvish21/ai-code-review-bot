"""Translate GitHub webhook events into persisted reviews + queued tasks."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.ai.rules import DEFAULT_ENABLED
from backend.models import RepoConfig, Repository, Review, ReviewStatus
from backend.tasks.review_tasks import process_review

logger = logging.getLogger(__name__)

# Events that should trigger a review.
PR_TRIGGER_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}


def upsert_repository(db: Session, repo_payload: dict, installation_id: int) -> Repository:
    github_repo_id = repo_payload["id"]
    repo = db.scalar(
        select(Repository).where(Repository.github_repo_id == github_repo_id)
    )
    owner = repo_payload["owner"]["login"]
    name = repo_payload["name"]
    if repo is None:
        repo = Repository(
            github_repo_id=github_repo_id,
            installation_id=installation_id,
            full_name=repo_payload["full_name"],
            owner=owner,
            name=name,
            private=repo_payload.get("private", False),
            default_branch=repo_payload.get("default_branch", "main"),
        )
        db.add(repo)
        db.flush()
        db.add(
            RepoConfig(
                repository_id=repo.id,
                enabled=True,
                rule_categories=dict(DEFAULT_ENABLED),
            )
        )
        db.flush()
    else:
        repo.installation_id = installation_id
        repo.full_name = repo_payload["full_name"]
        repo.owner = owner
        repo.name = name
        repo.private = repo_payload.get("private", repo.private)
    return repo


def handle_pull_request(db: Session, payload: dict) -> dict:
    action = payload.get("action")
    if action not in PR_TRIGGER_ACTIONS:
        return {"queued": False, "reason": f"ignored action: {action}"}

    pr = payload["pull_request"]
    if pr.get("draft") and action != "ready_for_review":
        return {"queued": False, "reason": "draft PR"}

    installation_id = payload.get("installation", {}).get("id")
    repo = upsert_repository(db, payload["repository"], installation_id)

    if repo.config and not repo.config.enabled:
        return {"queued": False, "reason": "reviews disabled for repo"}

    head_sha = pr["head"]["sha"]
    # Dedupe: don't re-review the same head SHA.
    existing = db.scalar(
        select(Review).where(
            Review.repository_id == repo.id,
            Review.pr_number == pr["number"],
            Review.head_sha == head_sha,
        )
    )
    if existing and existing.status in (
        ReviewStatus.queued,
        ReviewStatus.in_progress,
        ReviewStatus.completed,
    ):
        return {"queued": False, "reason": "already reviewed this commit"}

    review = Review(
        repository_id=repo.id,
        pr_number=pr["number"],
        pr_title=pr.get("title", ""),
        head_sha=head_sha,
        status=ReviewStatus.queued,
    )
    db.add(review)
    db.commit()

    process_review.delay(review.id)
    return {"queued": True, "review_id": review.id}


def handle_push(db: Session, payload: dict) -> dict:
    """Push events: register the repo and log. Reviews run on PRs, not raw pushes,
    but we track default-branch pushes to keep repo metadata fresh."""
    if "repository" not in payload:
        return {"queued": False, "reason": "no repository in payload"}
    installation_id = payload.get("installation", {}).get("id")
    repo = upsert_repository(db, payload["repository"], installation_id)
    db.commit()
    ref = payload.get("ref", "")
    return {"queued": False, "reason": f"push to {ref} on {repo.full_name} recorded"}


def handle_installation(db: Session, payload: dict) -> dict:
    """App installed / repos added — register all repositories."""
    installation_id = payload.get("installation", {}).get("id")
    repos = payload.get("repositories", []) or payload.get("repositories_added", [])
    count = 0
    for repo_payload in repos:
        # installation payloads carry a slim repo object; fill required fields.
        full_name = repo_payload["full_name"]
        owner, name = full_name.split("/", 1)
        merged = {
            "id": repo_payload["id"],
            "full_name": full_name,
            "name": repo_payload.get("name", name),
            "owner": {"login": owner},
            "private": repo_payload.get("private", False),
        }
        upsert_repository(db, merged, installation_id)
        count += 1
    db.commit()
    return {"queued": False, "reason": f"registered {count} repositories"}
