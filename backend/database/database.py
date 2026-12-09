"""Database connection adapter for SQLite and managed PostgreSQL."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4
from datetime import datetime, timezone


class _PostgresConnection:
    def __init__(self, connection: Any):
        self._connection = connection

    def execute(self, query: str, parameters=()):
        return self._connection.execute(query.replace("?", "%s"), parameters)

    def commit(self):
        self._connection.commit()

    def close(self):
        self._connection.close()

    def __enter__(self):
        self._connection.__enter__()
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            return self._connection.__exit__(exc_type, exc, traceback)
        finally:
            self._connection.close()


class Database:
    def __init__(self, database_path: str = "data/researchrag.db", database_url: str | None = None):
        self.database_url = (database_url or os.getenv("DATABASE_URL", "")).strip()
        self.is_postgres = bool(self.database_url)
        if self.is_postgres:
            self.database_path = None
        else:
            self.database_path = Path(database_path)
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        if self.is_postgres:
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:
                raise RuntimeError("PostgreSQL support requires psycopg[binary].") from exc
            url = self.database_url
            if url.startswith("postgres://"):
                url = "postgresql://" + url[len("postgres://"):]
            connection = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
            return _PostgresConnection(connection)
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self):
        if self.is_postgres:
            # PostgreSQL schema lifecycle is owned by Alembic migrations.
            return
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL, is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, filename TEXT NOT NULL, file_path TEXT NOT NULL,
                    file_type TEXT NOT NULL, file_size INTEGER NOT NULL, status TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL, error_message TEXT, user_id TEXT,
                    workspace_id TEXT
                )
            """)
            doc_cols = {row["name"] for row in connection.execute("PRAGMA table_info(documents)").fetchall()}
            for name, definition in (("user_id", "TEXT"), ("workspace_id", "TEXT")):
                if name not in doc_cols:
                    connection.execute(f"ALTER TABLE documents ADD COLUMN {name} {definition}")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS workspaces (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, name TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, workspace_id TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
            """)
            conv_cols = {row["name"] for row in connection.execute("PRAGMA table_info(conversations)").fetchall()}
            if "workspace_id" not in conv_cols:
                connection.execute("ALTER TABLE conversations ADD COLUMN workspace_id TEXT")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL, role TEXT NOT NULL,
                    content TEXT NOT NULL, created_at TEXT NOT NULL,
                    citations TEXT NOT NULL DEFAULT '[]',
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS document_cleanup_jobs (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            message_cols = {row["name"] for row in connection.execute("PRAGMA table_info(messages)").fetchall()}
            if "citations" not in message_cols:
                connection.execute("ALTER TABLE messages ADD COLUMN citations TEXT NOT NULL DEFAULT '[]'")
            now = datetime.now(timezone.utc).isoformat()
            for user in connection.execute("SELECT id FROM users").fetchall():
                user_id = user["id"]
                existing = connection.execute(
                    "SELECT id FROM workspaces WHERE user_id = ? ORDER BY created_at LIMIT 1",
                    (user_id,),
                ).fetchone()
                workspace_id = existing["id"] if existing else str(uuid4())
                if existing is None:
                    connection.execute(
                        "INSERT INTO workspaces (id, user_id, name, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                        (workspace_id, user_id, "My Workspace", now, now),
                    )
                connection.execute(
                    "UPDATE documents SET workspace_id = ? WHERE user_id = ? AND workspace_id IS NULL",
                    (workspace_id, user_id),
                )
                connection.execute(
                    "UPDATE conversations SET workspace_id = ? WHERE user_id = ? AND workspace_id IS NULL",
                    (workspace_id, user_id),
                )
            connection.execute("CREATE INDEX IF NOT EXISTS ix_workspaces_user_id ON workspaces(user_id)")
            connection.execute("CREATE INDEX IF NOT EXISTS ix_documents_workspace_id ON documents(workspace_id)")
            connection.execute("CREATE INDEX IF NOT EXISTS ix_conversations_workspace_id ON conversations(workspace_id)")
            connection.commit()
