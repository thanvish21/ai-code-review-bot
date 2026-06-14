"""GitHub App API client.

Handles App authentication (JWT -> installation access token), fetching PR
diffs and metadata, and posting reviews with inline comments.

Docs:
  - App auth: https://docs.github.com/apps/creating-github-apps/authenticating
  - Reviews:  https://docs.github.com/rest/pulls/reviews
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt

from backend.config import Settings, get_settings

_ACCEPT_JSON = "application/vnd.github+json"
_ACCEPT_DIFF = "application/vnd.github.v3.diff"
_API_VERSION = "2022-11-28"


@dataclass
class InlineComment:
    path: str
    line: int
    body: str
    side: str = "RIGHT"  # RIGHT = new version, LEFT = old version


class GitHubError(RuntimeError):
    pass


class GitHubAppClient:
    """Authenticated client scoped to a single installation."""

    def __init__(self, installation_id: int, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.installation_id = installation_id
        self._token: str | None = None
        self._token_expiry: float = 0.0

    # --- auth ---
    def _app_jwt(self) -> str:
        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + 9 * 60,  # max 10 min; leave headroom
            "iss": self.settings.github_app_id,
        }
        private_key = self.settings.load_private_key()
        return jwt.encode(payload, private_key, algorithm="RS256")

    def _installation_token(self) -> str:
        if self._token and time.time() < self._token_expiry - 60:
            return self._token

        url = (
            f"{self.settings.github_api_base}"
            f"/app/installations/{self.installation_id}/access_tokens"
        )
        headers = {
            "Authorization": f"Bearer {self._app_jwt()}",
            "Accept": _ACCEPT_JSON,
            "X-GitHub-Api-Version": _API_VERSION,
        }
        resp = httpx.post(url, headers=headers, timeout=30)
        if resp.status_code != 201:
            raise GitHubError(
                f"Failed to mint installation token: {resp.status_code} {resp.text}"
            )
        data = resp.json()
        self._token = data["token"]
        # expires_at is ISO8601; refresh ~55 min in to be safe
        self._token_expiry = time.time() + 55 * 60
        return self._token

    def _headers(self, accept: str = _ACCEPT_JSON) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._installation_token()}",
            "Accept": accept,
            "X-GitHub-Api-Version": _API_VERSION,
        }

    # --- reads ---
    def get_pull_request(self, owner: str, repo: str, number: int) -> dict[str, Any]:
        url = f"{self.settings.github_api_base}/repos/{owner}/{repo}/pulls/{number}"
        resp = httpx.get(url, headers=self._headers(), timeout=30)
        self._raise_for_status(resp)
        return resp.json()

    def get_pull_request_diff(self, owner: str, repo: str, number: int) -> str:
        url = f"{self.settings.github_api_base}/repos/{owner}/{repo}/pulls/{number}"
        resp = httpx.get(url, headers=self._headers(_ACCEPT_DIFF), timeout=60)
        self._raise_for_status(resp)
        return resp.text

    def get_pull_request_files(
        self, owner: str, repo: str, number: int
    ) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        page = 1
        while True:
            url = (
                f"{self.settings.github_api_base}"
                f"/repos/{owner}/{repo}/pulls/{number}/files"
            )
            resp = httpx.get(
                url,
                headers=self._headers(),
                params={"per_page": 100, "page": page},
                timeout=30,
            )
            self._raise_for_status(resp)
            batch = resp.json()
            files.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return files

    def get_file_content(
        self, owner: str, repo: str, path: str, ref: str
    ) -> str | None:
        url = f"{self.settings.github_api_base}/repos/{owner}/{repo}/contents/{path}"
        resp = httpx.get(
            url,
            headers=self._headers("application/vnd.github.raw"),
            params={"ref": ref},
            timeout=30,
        )
        if resp.status_code == 404:
            return None
        self._raise_for_status(resp)
        return resp.text

    def get_installation_repos(self) -> list[dict[str, Any]]:
        repos: list[dict[str, Any]] = []
        page = 1
        while True:
            url = f"{self.settings.github_api_base}/installation/repositories"
            resp = httpx.get(
                url,
                headers=self._headers(),
                params={"per_page": 100, "page": page},
                timeout=30,
            )
            self._raise_for_status(resp)
            data = resp.json()
            batch = data.get("repositories", [])
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return repos

    # --- writes ---
    def create_review(
        self,
        owner: str,
        repo: str,
        number: int,
        commit_id: str,
        body: str,
        event: str,  # COMMENT | REQUEST_CHANGES | APPROVE
        comments: list[InlineComment],
    ) -> dict[str, Any]:
        """Post a single review bundling all inline comments atomically."""
        url = (
            f"{self.settings.github_api_base}"
            f"/repos/{owner}/{repo}/pulls/{number}/reviews"
        )
        payload = {
            "commit_id": commit_id,
            "body": body,
            "event": event,
            "comments": [
                {"path": c.path, "line": c.line, "side": c.side, "body": c.body}
                for c in comments
            ],
        }
        resp = httpx.post(url, headers=self._headers(), json=payload, timeout=60)
        # GitHub rejects comments on lines outside the diff (422). Retry without
        # the offending inline comments, falling back to a summary-only review.
        if resp.status_code == 422 and comments:
            payload["comments"] = []
            payload["body"] = (
                body
                + "\n\n_Note: some inline comments referenced lines outside the "
                "diff and were omitted._"
            )
            resp = httpx.post(url, headers=self._headers(), json=payload, timeout=60)
        self._raise_for_status(resp)
        return resp.json()

    def post_check_run(
        self,
        owner: str,
        repo: str,
        head_sha: str,
        conclusion: str,  # success | failure | neutral
        title: str,
        summary: str,
    ) -> dict[str, Any]:
        url = f"{self.settings.github_api_base}/repos/{owner}/{repo}/check-runs"
        payload = {
            "name": "AI Code Review",
            "head_sha": head_sha,
            "status": "completed",
            "conclusion": conclusion,
            "output": {"title": title, "summary": summary},
        }
        resp = httpx.post(url, headers=self._headers(), json=payload, timeout=30)
        self._raise_for_status(resp)
        return resp.json()

    @staticmethod
    def _raise_for_status(resp: httpx.Response) -> None:
        if resp.status_code >= 400:
            raise GitHubError(f"GitHub API {resp.status_code}: {resp.text[:500]}")
