"""Webhook delivery log endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import WebhookLog
from backend.schemas import WebhookLogOut

router = APIRouter(prefix="/api/webhook-logs", tags=["webhook-logs"])


@router.get("", response_model=list[WebhookLogOut])
def list_logs(
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(WebhookLog).order_by(WebhookLog.created_at.desc()).limit(limit)
    ).all()
