"""SQLite persistence for projects, feedback, briefs, and proposals."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Iterator


def data_directory() -> Path:
    """Return the configured local data directory."""
    configured = os.environ.get("GAME_GARDEN_HOME")
    return Path(configured).expanduser() if configured else Path.cwd() / ".game_garden"


def database_path() -> Path:
    return data_directory() / "studio.db"


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Open the database and ensure the schema exists."""
    db_path = path or database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    initialize(connection)
    return connection


def initialize(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'idea'
                CHECK (status IN ('idea', 'planning', 'in_progress', 'review', 'approved', 'archived')),
            project_path TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            category TEXT NOT NULL DEFAULT 'general',
            text TEXT NOT NULL,
            applies_to_future INTEGER NOT NULL DEFAULT 0 CHECK (applies_to_future IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS briefs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            model TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            model TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'issue_created')),
            issue_url TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    _migrate_portfolio_proposals(connection)
    connection.commit()


def _migrate_portfolio_proposals(connection: sqlite3.Connection) -> None:
    """Allow proposals to describe new games rather than belonging to an existing project."""
    columns = {row["name"]: row for row in connection.execute("PRAGMA table_info(proposals)")}
    project_id = columns.get("project_id")
    if project_id is None or not project_id["notnull"]:
        return

    connection.execute(
        "CREATE TABLE proposals_new ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, "
        "content TEXT NOT NULL, model TEXT NOT NULL, "
        "status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'issue_created')), "
        "issue_url TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    connection.execute(
        "INSERT INTO proposals_new (id, project_id, content, model, status, issue_url, created_at) "
        "SELECT id, project_id, content, model, status, issue_url, created_at FROM proposals"
    )
    connection.execute("DROP TABLE proposals")
    connection.execute("ALTER TABLE proposals_new RENAME TO proposals")


def connection_context(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager helper that always closes a connection."""
    with closing(connect(path)) as connection:
        try:
            yield connection
        finally:
            connection.close()
