# 🤖 AI Code Review Bot

A production-grade **GitHub App** that runs AI-powered code review on every pull
request using the **Claude API**. It fetches the PR diff, analyzes each changed
file for bugs and vulnerabilities, and posts **inline review comments with
suggested fixes** — then approves or requests changes automatically.

Built with **Python + FastAPI**, **Celery + Redis** for async processing, a
**React** dashboard, and **PostgreSQL** for persistence.

---

## Features

### Review engine (Claude)
- Analyzes each changed file with full PR context: title, description, linked issues
- Detects: **logic bugs, null-pointer risks, SQL injection, XSS, command injection,
  hardcoded secrets, N+1 queries, missing error handling, race conditions,
  performance issues**
- **Language-aware rules** for Python, JavaScript, TypeScript, Go, and Java
- Three **severity levels**: `critical` (blocks merge), `warning`, `suggestion`
- Generates **inline comments at exact line numbers** + GitHub `suggestion` blocks
  (one-click apply) + an **overall PR summary**
- Forced **structured output** via Claude tool-use → validated against the real diff
  (findings on non-commentable lines are snapped or dropped, never posted blindly)

### GitHub App
- Webhook server handling `pull_request.opened`, `pull_request.synchronize`,
  `push`, and `installation` events
- **HMAC-SHA256 signature verification** on every delivery
- GitHub App auth: JWT → installation access token (auto-refreshed)
- Posts a single atomic **review** (`APPROVE` / `REQUEST_CHANGES` / `COMMENT`)
  plus a **check run** to gate merges
- Custom **unified-diff parser** mapping every line to new-file line numbers and
  diff positions
- **Redis + Celery** queue so large PRs process asynchronously without blocking webhooks
- Commit-SHA dedupe — never reviews the same commit twice

### Dashboard (React + FastAPI)
- Repos with the app installed
- PR review history with metrics: issues found, bugs caught, decision, duration
- Per-review detail with every finding and suggested fix
- Config page: enable/disable rule categories, block threshold, clean-review posting
- Webhook delivery logs with signature/processing status

### Analytics
- Most common issues, issues per language, issues per severity
- Bugs caught, estimated time saved, average review time

---

## Architecture

```
                 ┌──────────────┐     webhook (HMAC verified)
   GitHub  ─────▶│  FastAPI app │──────────────┐
   PR event      │  /webhooks   │              │
                 └──────┬───────┘              ▼
                        │              ┌─────────────────┐
                        │  enqueue     │  Celery worker  │
                        ├─────────────▶│  process_review │
                        │   (Redis)    └────────┬────────┘
                        │                       │ 1. fetch diff (GitHub API)
                 ┌──────▼───────┐               │ 2. parse unified diff
                 │  PostgreSQL  │◀──────────────┤ 3. Claude review (tool-use)
                 │ reviews,     │   persist     │ 4. validate findings vs diff
                 │ comments,    │               │ 5. post review + check run
                 │ configs,     │               ▼
                 │ webhook_logs │        ┌──────────────┐
                 └──────┬───────┘        │  GitHub PR   │ inline comments,
                        │                │  review API  │ summary, approve/block
                 ┌──────▼───────┐        └──────────────┘
                 │ React        │  REST /api/*
                 │ dashboard    │◀───────  repos · reviews · analytics · logs
                 └──────────────┘
```

### Project layout
```
backend/
  config.py            settings (env / .env)
  database.py          SQLAlchemy engine + session
  models.py            repos, configs, reviews, comments, webhook logs
  schemas.py           Pydantic I/O + AI review contract
  github/
    client.py          App auth, fetch diff, post reviews/check-runs
    diff_parser.py     unified diff → structured hunks/lines
  ai/
    reviewer.py        Claude engine + finding validation
    prompts.py         system prompt + forced tool schema
    rules.py           rule catalogue + language detection/hints
  webhooks/
    router.py          signature verify + dispatch
    handlers.py        event → review row → queued task
  tasks/
    celery_app.py      Celery config
    review_tasks.py    end-to-end review pipeline
  api/                 repos · reviews · analytics · webhook_logs
  tests/               pytest suite
dashboard/             React + Vite + TypeScript
.github/workflows/ci.yml   matrix CI (Python 3.10/3.11/3.12)
```

---

## Installation

### 1. Create the GitHub App
1. **Settings → Developer settings → GitHub Apps → New GitHub App**
2. **Webhook URL**: `https://<your-host>/webhooks/github`
3. **Webhook secret**: a long random string (save it)
4. **Permissions**:
   - Pull requests: **Read & write**
   - Contents: **Read-only**
   - Checks: **Read & write** (optional, for merge gating)
   - Metadata: **Read-only**
5. **Subscribe to events**: Pull request, Push, Installation
6. Generate a **private key** (`.pem`) and download it
7. Note the **App ID**, then **Install** the app on your repos

### 2. Configure
```bash
cp .env.example .env
# fill in GITHUB_APP_ID, GITHUB_WEBHOOK_SECRET, ANTHROPIC_API_KEY,
# and point GITHUB_APP_PRIVATE_KEY_PATH at your downloaded .pem
```

### 3. Run with Docker (recommended)
```bash
# place your GitHub App key at ./github-app.private-key.pem
docker compose up --build
# API → http://localhost:8000   (Swagger at /docs)
```

This starts **Postgres**, **Redis**, the **FastAPI** server, and a **Celery worker**.

### 4. Run locally (without Docker)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# terminal 1 — API
uvicorn backend.main:app --reload

# terminal 2 — worker (needs Redis running)
celery -A backend.tasks.celery_app worker --loglevel=info

# terminal 3 — dashboard
cd dashboard && npm install && npm run dev   # http://localhost:5173
```

### 5. Expose your local webhook (dev)
```bash
# any tunnel works; point the App's webhook URL at it
ngrok http 8000     # → https://xxxx.ngrok.app/webhooks/github
```

Open a PR → within seconds the bot posts inline comments and a summary review.

---

## Configuration reference

| Variable | Default | Description |
|---|---|---|
| `GITHUB_APP_ID` | — | Your GitHub App ID |
| `GITHUB_APP_PRIVATE_KEY_PATH` | `./github-app.private-key.pem` | Path to the App private key |
| `GITHUB_WEBHOOK_SECRET` | — | Shared secret for HMAC verification |
| `ANTHROPIC_API_KEY` | — | Claude API key |
| `CLAUDE_MODEL` | `claude-opus-4-8` | Model used for reviews |
| `MAX_FILES_PER_REVIEW` | `40` | Cap on files reviewed per PR |
| `MAX_FILE_ADDITIONS` | `1500` | Skip files with more added lines |
| `IGNORE_GLOBS` | `*.lock,*.min.js,…` | Globs always skipped |
| `POST_CLEAN_REVIEWS` | `true` | Comment even when no issues found |

Per-repo overrides (enabled rule categories, block threshold) are editable from the
dashboard **Config** page and stored in the `repo_configs` table.

---

## Demo

> Screenshots live in `docs/screenshots/`. Add your own after a first run:
> dashboard overview, a PR with inline AI comments, and the config page.

```
docs/screenshots/
  ├── dashboard-overview.png     # metrics: reviews, bugs caught, time saved
  ├── pr-inline-comments.png     # Claude comments on a real PR
  └── repo-config.png            # rule-category toggles
```

Example inline comment the bot posts:

> 🔴 **CRITICAL · security** — SQL injection via string concatenation
>
> User input `user` is concatenated directly into the query, allowing injection.
> Use a parameterized query instead.
>
> ```suggestion
>     q = "SELECT * FROM users WHERE name = ?"
>     cursor.execute(q, (user,))
> ```
>
> _🤖 Generated by AI Code Review_

---

## Testing & quality

```bash
pytest                 # unit + integration tests with coverage
ruff check backend     # lint
mypy backend           # type check
```

**Latest run on this codebase:**

| Metric | Value |
|---|---|
| Tests | **23 passed** |
| Lint (ruff) | **All checks passed** |
| Coverage | **60% overall** — diff parser 88%, models/schemas 100%, rules 100% |
| Python versions (CI matrix) | 3.10, 3.11, 3.12 |

The suite covers the unified-diff parser (line-number mapping, additions/deletions,
new-file detection, commentable lines), the review engine's finding validation
(category gating, line snapping, drop logic), `decide_event` severity → GitHub event
mapping, and webhook HMAC verification + event dispatch.

---

## CI

`.github/workflows/ci.yml` runs a **matrix across Python 3.10 / 3.11 / 3.12** with a
Redis service container, executing ruff, mypy, and pytest, plus a separate job that
builds the dashboard. To use a **self-hosted runner**, change `runs-on: ubuntu-latest`
to `runs-on: self-hosted` (or add your runner's labels) in the `backend` job.

---

## How a review works (pipeline)

1. Webhook arrives → signature verified → logged
2. `pull_request.opened/synchronize` → repo upserted, `Review` row created, task queued
3. Celery worker fetches the PR diff via the GitHub API
4. Diff parsed into files/hunks/lines with accurate new-file line numbers
5. Claude is called with forced tool-use; returns structured findings + summary
6. Findings validated against the actual diff (disabled categories dropped, off-by
   lines snapped, out-of-diff lines removed)
7. A single review is posted: inline comments + summary, with event
   `REQUEST_CHANGES` / `COMMENT` / `APPROVE` based on the block threshold
8. A check run is posted to optionally gate the merge
9. Everything persisted for the dashboard and analytics

---

## License

MIT
