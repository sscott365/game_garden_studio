"""Project, feedback, brief, and proposal operations."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .database import connect

STATUSES = ("idea", "planning", "in_progress", "review", "approved", "archived")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "untitled-project"


def create_project(name: str, description: str = "", path: str | None = None) -> int:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Project name cannot be empty.")

    project_path = Path(path).expanduser() if path else Path("projects") / slugify(clean_name)
    project_path.mkdir(parents=True, exist_ok=True)
    with connect() as connection:
        cursor = connection.execute(
            "INSERT INTO projects (name, description, project_path) VALUES (?, ?, ?)",
            (clean_name, description.strip(), str(project_path)),
        )
        connection.commit()
        return int(cursor.lastrowid)


def list_projects() -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT id, name, description, status, project_path, created_at, updated_at "
            "FROM projects ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_project(project_id: int) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT id, name, description, status, project_path, created_at, updated_at "
            "FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()
    return dict(row) if row else None


def add_feedback(
    text: str,
    project_id: int | None = None,
    category: str = "general",
    applies_to_future: bool = False,
) -> int:
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("Feedback cannot be empty.")
    with connect() as connection:
        if project_id is not None and not connection.execute(
            "SELECT 1 FROM projects WHERE id = ?", (project_id,)
        ).fetchone():
            raise ValueError(f"Project {project_id} does not exist.")
        cursor = connection.execute(
            "INSERT INTO feedback (project_id, category, text, applies_to_future) "
            "VALUES (?, ?, ?, ?)",
            (project_id, category.strip() or "general", clean_text, int(applies_to_future)),
        )
        connection.commit()
        return int(cursor.lastrowid)


def list_feedback(project_id: int | None = None, future_only: bool = False) -> list[dict]:
    query = (
        "SELECT feedback.id, feedback.project_id, projects.name AS project_name, "
        "feedback.category, feedback.text, feedback.applies_to_future, feedback.created_at "
        "FROM feedback LEFT JOIN projects ON projects.id = feedback.project_id"
    )
    clauses = []
    parameters: list = []
    if project_id is not None:
        clauses.append("feedback.project_id = ?")
        parameters.append(project_id)
    if future_only:
        clauses.append("feedback.applies_to_future = 1")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY feedback.id"
    with connect() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def save_brief(project_id: int, content: str) -> int:
    if not content.strip():
        raise ValueError("Brief content cannot be empty.")
    with connect() as connection:
        cursor = connection.execute(
            "INSERT INTO briefs (project_id, content, model) VALUES (?, ?, ?)",
            (project_id, content.strip(), os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")),
        )
        connection.commit()
        return int(cursor.lastrowid)


def list_briefs(project_id: int) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT id, project_id, content, model, created_at FROM briefs "
            "WHERE project_id = ? ORDER BY id DESC",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_proposal(project_id: int | None, content: str) -> int:
    """Save a proposal; a NULL project_id means it is a portfolio-wide new-game proposal."""
    if not content.strip():
        raise ValueError("Proposal content cannot be empty.")
    with connect() as connection:
        if project_id is not None and not connection.execute(
            "SELECT 1 FROM projects WHERE id = ?", (project_id,)
        ).fetchone():
            raise ValueError(f"Project {project_id} does not exist.")
        cursor = connection.execute(
            "INSERT INTO proposals (project_id, content, model) VALUES (?, ?, ?)",
            (project_id, content.strip(), os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")),
        )
        connection.commit()
        return int(cursor.lastrowid)


def get_proposal(proposal_id: int) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT proposals.id, proposals.project_id, projects.name AS project_name, "
            "proposals.content, proposals.model, proposals.status, proposals.issue_url, "
            "proposals.created_at FROM proposals LEFT JOIN projects ON projects.id = proposals.project_id "
            "WHERE proposals.id = ?",
            (proposal_id,),
        ).fetchone()
    return dict(row) if row else None


def list_proposals(project_id: int | None = None) -> list[dict]:
    query = (
        "SELECT proposals.id, proposals.project_id, projects.name AS project_name, "
        "proposals.content, proposals.model, proposals.status, proposals.issue_url, proposals.created_at "
        "FROM proposals LEFT JOIN projects ON projects.id = proposals.project_id"
    )
    parameters: tuple = ()
    if project_id is not None:
        query += " WHERE proposals.project_id = ?"
        parameters = (project_id,)
    query += " ORDER BY proposals.id DESC"
    with connect() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def mark_proposal_issue_created(proposal_id: int, issue_url: str) -> None:
    with connect() as connection:
        cursor = connection.execute(
            "UPDATE proposals SET status = 'issue_created', issue_url = ? "
            "WHERE id = ? AND status = 'pending'",
            (issue_url, proposal_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            proposal = connection.execute("SELECT status FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
            if proposal is None:
                raise ValueError(f"Proposal {proposal_id} does not exist.")
            raise ValueError(f"Proposal {proposal_id} is already {proposal['status']} and cannot be submitted again.")
        connection.commit()
