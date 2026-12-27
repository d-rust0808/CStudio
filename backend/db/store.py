"""
workspace_projects/cstudio.db: what does not belong to a single version of a single episode.

Holds the history of shot edits, the AI director's operations, calls to video providers, and characters
and styles shared between episodes. An episode itself stays in episode_bible.json and its media folders,
so old episodes keep working and there is only one copy of the truth.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS shot_revisions (
    id INTEGER PRIMARY KEY, project_id TEXT NOT NULL, shot_id TEXT NOT NULL,
    created_at TEXT NOT NULL, author TEXT NOT NULL, before TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS shot_revisions_project ON shot_revisions (project_id, id);
CREATE TABLE IF NOT EXISTS director_operations (
    operation_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, created_at TEXT NOT NULL,
    status TEXT NOT NULL, directive TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS provider_calls (
    id INTEGER PRIMARY KEY, job_key TEXT NOT NULL, created_at TEXT NOT NULL, project_id TEXT NOT NULL,
    provider TEXT NOT NULL, target TEXT NOT NULL, remote_id TEXT, status TEXT NOT NULL,
    seconds REAL, error TEXT);
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, UNIQUE (kind, name));
CREATE TABLE IF NOT EXISTS asset_versions (
    asset_id INTEGER NOT NULL REFERENCES assets (id) ON DELETE CASCADE, version INTEGER NOT NULL,
    created_at TEXT NOT NULL, source_project TEXT NOT NULL, data TEXT NOT NULL, images TEXT NOT NULL,
    PRIMARY KEY (asset_id, version));
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA foreign_keys=ON")
            connection.executescript(_SCHEMA)
            with connection:
                yield connection
        finally:
            connection.close()

    # ---- edits that can be undone -----------------------------------------------------------

    def add_revision(self, project_id: str, shot_id: str, author: str, before: dict[str, Any]) -> None:
        with self._open() as db:
            db.execute(
                "INSERT INTO shot_revisions (project_id, shot_id, created_at, author, before) VALUES (?,?,?,?,?)",
                (project_id, shot_id, _now(), author, json.dumps(before, ensure_ascii=False)),
            )

    def revisions(self, project_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._open() as db:
            rows = db.execute(
                "SELECT * FROM shot_revisions WHERE project_id=? ORDER BY id DESC LIMIT ?", (project_id, limit)
            ).fetchall()
        return [{**dict(row), "before": json.loads(row["before"])} for row in rows]

    def drop_revision(self, revision_id: int) -> None:
        with self._open() as db:
            db.execute("DELETE FROM shot_revisions WHERE id=?", (revision_id,))

    def clear_revisions(self, project_id: str) -> None:
        with self._open() as db:
            db.execute("DELETE FROM shot_revisions WHERE project_id=?", (project_id,))

    # ---- the AI director --------------------------------------------------------------------

    def create_operation(self, operation_id: str, project_id: str, directive: str, data: dict[str, Any]) -> bool:
        """False when this operation already exists, so a repeated request does nothing twice."""
        with self._open() as db:
            added = db.execute(
                "INSERT OR IGNORE INTO director_operations VALUES (?,?,?,?,?,?)",
                (operation_id, project_id, _now(), "running", directive, json.dumps(data, ensure_ascii=False)),
            )
            return added.rowcount == 1

    def save_operation(self, operation_id: str, status: str, data: dict[str, Any]) -> None:
        with self._open() as db:
            db.execute(
                "UPDATE director_operations SET status=?, data=? WHERE operation_id=?",
                (status, json.dumps(data, ensure_ascii=False), operation_id),
            )

    def operations(self, project_id: str | None = None, operation_id: str | None = None) -> list[dict[str, Any]]:
        """Oldest first."""
        column, value = ("operation_id", operation_id) if operation_id else ("project_id", project_id)
        with self._open() as db:
            rows = db.execute(
                f"SELECT * FROM director_operations WHERE {column}=? ORDER BY created_at DESC LIMIT 40", (value,)
            ).fetchall()
        return [{**dict(row), **json.loads(row["data"]), "data": None} for row in reversed(rows)]

    def interrupt_running_operations(self) -> None:
        with self._open() as db:
            db.execute("UPDATE director_operations SET status='interrupted' WHERE status='running'")

    # ---- video providers --------------------------------------------------------------------

    def start_call(self, job_key: str, project_id: str, provider: str, target: str) -> int:
        with self._open() as db:
            return int(
                db.execute(
                    "INSERT INTO provider_calls (job_key, created_at, project_id, provider, target, status) "
                    "VALUES (?,?,?,?,?,'running')",
                    (job_key, _now(), project_id, provider, target),
                ).lastrowid
                or 0
            )

    def update_call(self, call_id: int, **values: Any) -> None:
        names = [n for n in values if n in ("remote_id", "status", "seconds", "error")]
        with self._open() as db:
            db.execute(
                f"UPDATE provider_calls SET {', '.join(f'{n}=?' for n in names)} WHERE id=?",
                (*(values[n] for n in names), call_id),
            )

    def unfinished_call(self, job_key: str) -> dict[str, Any] | None:
        """A job already accepted by a provider whose video was never collected."""
        with self._open() as db:
            row = db.execute(
                "SELECT * FROM provider_calls WHERE job_key=? AND status='running' AND remote_id IS NOT NULL "
                "ORDER BY id DESC LIMIT 1",
                (job_key,),
            ).fetchone()
        return dict(row) if row else None

    def was_refused(self, job_key: str, provider: str) -> bool:
        """The provider already turned down exactly this picture and text because of its content."""
        with self._open() as db:
            rows = db.execute(
                "SELECT error FROM provider_calls WHERE job_key=? AND provider=? AND status='failed'", (job_key, provider)
            ).fetchall()
        return any(word in (row["error"] or "").lower() for row in rows for word in ("vi phạm", "chính sách", "nhạy cảm"))

    def count_calls(self, project_id: str, target: str | None = None, skip: list[str] | None = None) -> int:
        """Clips a provider accepted, or may have accepted. Providers named in `skip` are not counted."""
        with self._open() as db:
            rows = db.execute(
                "SELECT provider FROM provider_calls WHERE project_id=? AND (? IS NULL OR target=?) "
                "AND (remote_id IS NOT NULL OR status='unknown')",
                (project_id, target, target),
            ).fetchall()
        return sum(row["provider"] not in (skip or []) for row in rows)

    def calls(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._open() as db:
            return [dict(r) for r in db.execute("SELECT * FROM provider_calls ORDER BY id DESC LIMIT ?", (limit,))]

    # ---- shared characters and styles -------------------------------------------------------

    def add_asset(self, kind: str, name: str, project_id: str, data: dict[str, Any], images: list[str]) -> int:
        """Save as a new version when the name already exists. Returns the asset id."""
        with self._open() as db:
            db.execute("INSERT OR IGNORE INTO assets (kind, name) VALUES (?,?)", (kind, name))
            asset_id = db.execute("SELECT id FROM assets WHERE kind=? AND name=?", (kind, name)).fetchone()[0]
            version = db.execute(
                "SELECT COALESCE(MAX(version), 0) + 1 FROM asset_versions WHERE asset_id=?", (asset_id,)
            ).fetchone()[0]
            db.execute(
                "INSERT INTO asset_versions VALUES (?,?,?,?,?,?)",
                (asset_id, version, _now(), project_id, json.dumps(data, ensure_ascii=False), json.dumps(images)),
            )
            return int(asset_id)

    def assets(self, ids: list[int] | None = None) -> list[dict[str, Any]]:
        """Every asset in its newest version."""
        with self._open() as db:
            rows = db.execute(
                "SELECT a.id, a.kind, a.name, v.version, v.source_project, v.data, v.images FROM assets a "
                "JOIN asset_versions v ON v.asset_id = a.id AND v.version = "
                "(SELECT MAX(version) FROM asset_versions WHERE asset_id = a.id) ORDER BY a.kind, a.name"
            ).fetchall()
        return [
            {**dict(r), "data": json.loads(r["data"]), "images": json.loads(r["images"])}
            for r in rows
            if ids is None or r["id"] in ids
        ]

    def delete_asset(self, asset_id: int) -> None:
        with self._open() as db:
            db.execute("DELETE FROM assets WHERE id=?", (asset_id,))


def open_store(workspace_root: Path) -> Store:
    return Store(workspace_root / "cstudio.db")