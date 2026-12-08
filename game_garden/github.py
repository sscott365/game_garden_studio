"""GitHub Issues API client for approved proposals."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request


API_ROOT = "https://api.github.com/repos"


def create_issue(repository: str, token: str, title: str, body: str) -> dict:
    """Create one issue in owner/repo and return its number, title, and URL."""
    parts = repository.split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise ValueError("Repository must be written as owner/name.")
    if not token.strip():
        raise ValueError("A GitHub token is required. Set GH_TOKEN or GITHUB_TOKEN.")
    if not title.strip():
        raise ValueError("Issue title cannot be empty.")

    url = f"{API_ROOT}/{parts[0]}/{parts[1]}/issues"
    payload = json.dumps({"title": title.strip()[:250], "body": body}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token.strip()}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "Game-Garden-Studio",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub issue creation failed (HTTP {error.code}): {detail}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach GitHub to create the issue: {error.reason}") from error

    if not result.get("html_url") or not result.get("number"):
        raise RuntimeError("GitHub returned an incomplete issue response; the issue may have been created.")
    return {"number": result["number"], "title": result.get("title", title), "html_url": result["html_url"]}
