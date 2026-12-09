"""Automated Gemini coding-worker and one-at-a-time queue."""

from __future__ import annotations

import json
import os
import re

from . import github
from .gemini import generate_code_task


ACTIVE_LABEL = "gemini-active"
READY_LABEL = "gemini-ready"


def active_pull_requests(repository: str, token: str) -> list[dict]:
    """Return open pull requests owned by the Gemini worker queue."""
    return [
        pull
        for pull in github.list_open_pull_requests(repository, token)
        if any(label.get("name") == ACTIVE_LABEL for label in pull.get("labels", []))
    ]


def status(repository: str, token: str, limit: int = 1) -> dict:
    limit = max(1, int(limit))
    active = active_pull_requests(repository, token)
    ready = [
        issue for issue in github.list_ready_issues(repository, token)
        if "pull_request" not in issue
    ]
    return {
        "limit": limit,
        "active_count": len(active),
        "active_pull_requests": active,
        "ready_issue_count": len(ready),
        "ready_issues": ready,
        "capacity_available": len(active) < limit,
    }


def _safe_branch_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return (slug or "game-task")[:40].rstrip("-")


def _safe_project_path(path: str) -> str:
    path = path.replace("\\", "/").strip().strip("/")
    if not path.startswith("projects/"):
        raise ValueError("Gemini may only create or update files below projects/. ")
    if ".." in path.split("/"):
        raise ValueError("Gemini returned an unsafe file path containing '..'.")
    if path.endswith("/"):
        raise ValueError("Gemini returned a directory path instead of a file path.")
    return path


def run_issue(repository: str, token: str, issue_number: int | None = None, limit: int = 1) -> dict:
    """Generate one draft PR for an explicitly ready issue, if capacity allows."""
    queue = status(repository, token, limit)
    if not queue["capacity_available"]:
        return {"started": False, "reason": "queue_full", **queue}

    if issue_number is None:
        ready = queue["ready_issues"]
        if not ready:
            return {"started": False, "reason": "no_ready_issue", **queue}
        issue = ready[0]
    else:
        issue = github.get_issue(repository, token, issue_number)
        labels = {label.get("name") if isinstance(label, dict) else str(label) for label in issue.get("labels", [])}
        if issue.get("state") != "open" or "pull_request" in issue or READY_LABEL not in labels:
            return {"started": False, "reason": "issue_not_ready", **queue}

    issue_number = int(issue["number"])
    repo = github.get_repository(repository, token)
    base = repo["default_branch"]
    context = github.get_default_branch_tree(repository, token, base)

    generated = generate_code_task(issue["title"], issue.get("body") or "", context)
    files = generated.get("files")
    if not isinstance(files, list) or not files:
        raise RuntimeError("Gemini did not return any files to create or update.")

    branch = f"gemini/{issue_number}-{_safe_branch_slug(issue['title'])}"
    try:
        base_sha = github.get_ref_sha(repository, token, f"heads/{base}")
        github.create_ref(repository, token, branch, base_sha)
    except RuntimeError as error:
        if "422" not in str(error):
            raise

    commit_message = f"Implement {issue['title'][:180]}"
    for file in files:
        if not isinstance(file, dict):
            raise RuntimeError("Gemini returned an invalid file entry.")
        path = _safe_project_path(str(file.get("path", "")))
        content = file.get("content")
        if not isinstance(content, str):
            raise RuntimeError(f"Gemini returned non-text content for {path}.")

        existing_sha = None
        try:
            existing = github.get_contents(repository, token, path, branch)
            existing_sha = existing.get("sha")
        except RuntimeError:
            pass
        github.put_file(repository, token, branch, path, content, commit_message, existing_sha)

    pr_body = (
        f"Closes #{issue_number}\n\n"
        f"{generated.get('summary', 'Gemini-generated implementation')}\n\n"
        "## Automated review\n"
        "- Run the repository checks and playtest the build.\n"
        "- This PR is not automatically merged.\n"
        "- Keep the `gemini-active` label until human approval is complete.\n"
    )
    pull = github.create_pull_request(
        repository,
        token,
        f"Gemini: {issue['title']}",
        pr_body,
        branch,
        base,
        draft=True,
    )
    github.update_pull_request_labels(repository, token, pull["number"], [ACTIVE_LABEL])

    existing_labels = issue.get("labels", [])
    label_names = [
        label.get("name") if isinstance(label, dict) else str(label)
        for label in existing_labels
    ]
    if READY_LABEL in label_names:
        label_names.remove(READY_LABEL)
    if ACTIVE_LABEL not in label_names:
        label_names.append(ACTIVE_LABEL)
    github.update_issue_labels(repository, token, issue_number, label_names)

    return {
        "started": True,
        "issue": issue,
        "pull_request": pull,
        "branch": branch,
        "files_written": len(files),
    }
