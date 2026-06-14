"""Repo listing and per-repo config endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import RepoConfig, Repository
from backend.schemas import RepoConfigOut, RepoConfigUpdate, RepoOut

router = APIRouter(prefix="/api/repos", tags=["repos"])


@router.get("", response_model=list[RepoOut])
def list_repos(db: Session = Depends(get_db)):
    return db.scalars(select(Repository).order_by(Repository.full_name)).all()


@router.get("/{repo_id}", response_model=RepoOut)
def get_repo(repo_id: int, db: Session = Depends(get_db)):
    repo = db.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(404, "repo not found")
    return repo


@router.get("/{repo_id}/config", response_model=RepoConfigOut)
def get_config(repo_id: int, db: Session = Depends(get_db)):
    repo = db.get(Repository, repo_id)
    if repo is None or repo.config is None:
        raise HTTPException(404, "config not found")
    return repo.config


@router.put("/{repo_id}/config", response_model=RepoConfigOut)
def update_config(
    repo_id: int, update: RepoConfigUpdate, db: Session = Depends(get_db)
):
    repo = db.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(404, "repo not found")
    config = repo.config or RepoConfig(repository_id=repo.id)
    data = update.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(config, key, value)
    db.add(config)
    db.commit()
    db.refresh(config)
    return config
