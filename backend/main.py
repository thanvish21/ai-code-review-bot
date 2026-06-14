"""FastAPI application entrypoint: webhooks + dashboard API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import analytics, repos, reviews, webhook_logs
from backend.config import get_settings
from backend.database import init_db
from backend.webhooks.router import router as webhook_router

settings = get_settings()
logging.basicConfig(level=settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AI Code Review Bot",
    version="0.1.0",
    description="GitHub App for AI-powered pull request review using Claude.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.dashboard_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(webhook_router)
app.include_router(repos.router)
app.include_router(reviews.router)
app.include_router(analytics.router)
app.include_router(webhook_logs.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "model": settings.claude_model}


@app.get("/", tags=["meta"])
def root():
    return {"service": "ai-code-review-bot", "docs": "/docs"}
