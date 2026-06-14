"""GitHub webhook endpoint with HMAC signature verification."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models import WebhookLog
from backend.webhooks import handlers

logger = logging.getLogger(__name__)
router = APIRouter(tags=["webhooks"])
settings = get_settings()


def verify_signature(body: bytes, signature: str | None) -> bool:
    """Validate the X-Hub-Signature-256 header against the shared secret."""
    if not settings.github_webhook_secret:
        logger.warning("No webhook secret configured — rejecting.")
        return False
    if not signature or not signature.startswith("sha256="):
        return False
    expected = (
        "sha256="
        + hmac.new(
            settings.github_webhook_secret.encode(), body, hashlib.sha256
        ).hexdigest()
    )
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/github")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(default=""),
    x_github_delivery: str = Header(default=""),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    body = await request.body()
    valid = verify_signature(body, x_hub_signature_256)

    log = WebhookLog(
        delivery_id=x_github_delivery,
        event=x_github_event,
        signature_valid=valid,
        payload_excerpt=body[:500].decode("utf-8", errors="replace"),
    )

    if not valid:
        log.status_code = 401
        log.detail = "invalid signature"
        db.add(log)
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        log.status_code = 400
        log.detail = "invalid JSON"
        db.add(log)
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc

    log.action = payload.get("action")
    log.repo_full_name = payload.get("repository", {}).get("full_name")

    result = _dispatch(db, x_github_event, payload)

    log.processed = result.get("queued", False)
    log.detail = result.get("reason") or json.dumps(result)
    db.add(log)
    db.commit()

    return {"ok": True, **result}


def _dispatch(db: Session, event: str, payload: dict) -> dict:
    if event == "pull_request":
        return handlers.handle_pull_request(db, payload)
    if event == "push":
        return handlers.handle_push(db, payload)
    if event in ("installation", "installation_repositories"):
        return handlers.handle_installation(db, payload)
    if event == "ping":
        return {"queued": False, "reason": "pong"}
    return {"queued": False, "reason": f"unhandled event: {event}"}
