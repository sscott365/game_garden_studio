"""GitHub API helpers for issue, pull-request, and repository automation."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.error
import urllib.request


API_ROOT = "https://api.github.com/repos"


def _repository_parts(repository: str) -> tuple[str, str]:
    parts = repository.split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise ValueError("Repository must be written as owner/name.")
    return parts[0], parts[1]


def _headers(token: str) -> dict[str, str]:
    if not token.strip():
        raise ValueError("A GitHub token is required. Set GH_TOKEN or GITHUB_TOKEN.")
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token.strip()}",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "Game-Garden-Studio",
    }


def _request(method: str, url: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers=_headers(token),
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API request failed (HTTP {error.code}): {detail}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach GitHub: {error.reason}") from error


def create_issue(repository: str, token: str, title: str, body: str) -> dict:
    """Create one issue and return its number, title, and URL."""
    owner, name = _repository_parts(repository)
    if not title.strip():
        raise ValueError("Issue title cannot be empty.")
    result = _request(
        "POST",
        f"{API_ROOT}/{owner}/{name}/issues",
        token,
        {"title": title.strip()[:250], "body": body},
    )
    if not result.get("html_url") or not result.get("number"):
        raise RuntimeError("GitHub returned an incomplete issue response; the issue may have been created.")
    return {"number": result["number"], "title": result.get("title", title), "html_url": result["html_url"]}


def get_repository(repository: str, token: str) -> dict:
    owner, name = _repository_parts(repository)
    return _request("GET", f"{API_ROOT}/{owner}/{name}", token)


def get_issue(repository: str, token: str, issue_number: int) -> dict:
    owner, name = _repository_parts(repository)
    return _request("GET", f"{API_ROOT}/{owner}/{name}/issues/{issue_number}", token)


def list_ready_issues(repository: str, token: str) -> list[dict]:
    owner, name = _repository_parts(repository)
    query = urllib.parse.urlencode({"state": "open", "labels": "gemini-ready", "per_page": 100})
    return _request("GET", f"{API_ROOT}/{owner}/{name}/issues?{query}", token)


def list_open_pull_requests(repository: str, token: str) -> list[dict]:
    owner, name = _repository_parts(repository)
    query = urllib.parse.urlencode({"state": "open", "per_page": 100})
    return _request("GET", f"{API_ROOT}/{owner}/{name}/pulls?{query}", token)


def get_ref_sha(repository: str, token: str, ref: str) -> str:
    owner, name = _repository_parts(repository)
    result = _request("GET", f"{API_ROOT}/{owner}/{name}/git/ref/{urllib.parse.quote(ref, safe='/')}", token)
    sha = result.get("object", {}).get("sha")
    if not sha:
        raise RuntimeError(f"Could not resolve branch ref: {ref}")
    return sha


def create_ref(repository: str, token: str, ref: str, sha: str) -> dict:
    owner, name = _repository_parts(repository)
    return _request("POST", f"{API_ROOT}/{owner}/{name}/git/refs", token, {"ref": f"refs/heads/{ref}", "sha": sha})


def get_contents(repository: str, token: str, path: str, ref: str) -> dict:
    owner, name = _repository_parts(repository)
    query = urllib.parse.urlencode({"ref": ref})
    return _request("GET", f"{API_ROOT}/{owner}/{name}/contents/{urllib.parse.quote(path, safe='/')}?{query}", token)


def put_file(repository: str, token: str, branch: str, path: str, content: str, message: str, sha: str | None = None) -> dict:
    owner, name = _repository_parts(repository)
    import base64

    payload: dict = {
        "message": message,
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha
    return _request("PUT", f"{API_ROOT}/{owner}/{name}/contents/{urllib.parse.quote(path, safe='/')}", token, payload)


def create_pull_request(repository: str, token: str, title: str, body: str, head: str, base: str, draft: bool = True) -> dict:
    owner, name = _repository_parts(repository)
    result = _request(
        "POST",
        f"{API_ROOT}/{owner}/{name}/pulls",
        token,
        {"title": title[:250], "body": body, "head": head, "base": base, "draft": draft},
    )
    if not result.get("html_url") or not result.get("number"):
        raise RuntimeError("GitHub returned an incomplete pull request response.")
    return {"number": result["number"], "title": result.get("title", title), "html_url": result["html_url"]}


def update_issue_labels(repository: str, token: str, issue_number: int, labels: list[str]) -> dict:
    owner, name = _repository_parts(repository)
    return _request("PATCH", f"{API_ROOT}/{owner}/{name}/issues/{issue_number}", token, {"labels": labels})


def update_pull_request_labels(repository: str, token: str, pull_number: int, labels: list[str]) -> dict:
    owner, name = _repository_parts(repository)
    return _request("PATCH", f"{API_ROOT}/{owner}/{name}/issues/{pull_number}", token, {"labels": labels})


def get_default_branch_tree(repository: str, token: str, branch: str, max_files: int = 25) -> str:
    """Fetch a bounded text context for Gemini from the repository."""
    owner, name = _repository_parts(repository)
    query = urllib.parse.urlencode({"recursive": "1", "ref": branch})
    result = _request("GET", f"{API_ROOT}/{owner}/{name}/git/trees/{urllib.parse.quote(branch, safe='')}?{query}", token)
    sections: list[str] = []
    count = 0
    for item in result.get("tree", []):
        path = item.get("path", "")
        if item.get("type") != "blob" or not path.startswith("projects/"):
            continue
        if not path.lower().endswith((".gd", ".tscn", ".godot", ".py", ".js", ".html", ".css", ".json", ".md", ".txt")):
            continue
        if count >= max_files:
            break
        try:
            blob = get_contents(repository, token, path, branch)
            if blob.get("encoding") == "base64" and blob.get("content"):
                import base64

                data = base64.b64decode(blob["content"].replace("\n", ""), validate=False).decode("utf-8", errors="replace")
                sections.append(f"### {path}\n```\n{data[:12000]}\n```")
                count += 1
        except RuntimeError:
            continue
    return "\n\n".join(sections[:max_files])


def delete_ref(repository: str, token: str, ref: str) -> dict:
    """Delete a branch ref, used to release the worker lock."""
    owner, name = _repository_parts(repository)
    encoded_ref = urllib.parse.quote(ref, safe="/")
    return _request(
        "DELETE",
        f"{API_ROOT}/{owner}/{name}/git/refs/heads/{encoded_ref}",
        token,
    )
