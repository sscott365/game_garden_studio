"""Project and feedback operations."""

from __future__ import annotations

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


def list_feedback(project_id: int | None = None) -> list[dict]:
    query = (
        "SELECT feedback.id, feedback.project_id, projects.name AS project_name, "
        "feedback.category, feedback.text, feedback.applies_to_future, feedback.created_at "
        "FROM feedback LEFT JOIN projects ON projects.id = feedback.project_id"
    )
    parameters: tuple = ()
    if project_id is not None:
        query += " WHERE feedback.project_id = ?"
        parameters = (project_id,)
    query += " ORDER BY feedback.id"
    with connect() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]
