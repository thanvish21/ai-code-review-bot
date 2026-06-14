"""Tests for webhook signature verification and event dispatch."""

import hashlib
import hmac

from backend.webhooks import handlers
from backend.webhooks.router import verify_signature

SECRET = "testsecret"  # matches conftest env


def _sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_valid():
    body = b'{"hello":"world"}'
    assert verify_signature(body, _sign(body)) is True


def test_verify_signature_invalid():
    body = b'{"hello":"world"}'
    assert verify_signature(body, "sha256=deadbeef") is False


def test_verify_signature_missing():
    assert verify_signature(b"x", None) is False
    assert verify_signature(b"x", "garbage") is False


def test_handle_pull_request_ignores_closed(db_session):
    payload = {
        "action": "closed",
        "pull_request": {"number": 1, "head": {"sha": "abc"}, "title": "t"},
        "repository": {
            "id": 1,
            "full_name": "o/r",
            "name": "r",
            "owner": {"login": "o"},
        },
        "installation": {"id": 99},
    }
    result = handlers.handle_pull_request(db_session, payload)
    assert result["queued"] is False


def test_handle_pull_request_skips_draft(db_session):
    payload = {
        "action": "opened",
        "pull_request": {
            "number": 2,
            "head": {"sha": "def"},
            "title": "t",
            "draft": True,
        },
        "repository": {
            "id": 1,
            "full_name": "o/r",
            "name": "r",
            "owner": {"login": "o"},
        },
        "installation": {"id": 99},
    }
    result = handlers.handle_pull_request(db_session, payload)
    assert result["queued"] is False
    assert "draft" in result["reason"]


def test_upsert_repository_creates_config(db_session):
    repo = handlers.upsert_repository(
        db_session,
        {"id": 5, "full_name": "o/r", "name": "r", "owner": {"login": "o"}},
        installation_id=42,
    )
    db_session.commit()
    assert repo.config is not None
    assert repo.config.enabled is True
    assert repo.installation_id == 42
