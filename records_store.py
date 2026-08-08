"""One SQLite connection per Flask request. Keep local data outside static files."""
import sqlite3
from pathlib import Path

from flask import current_app, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    secret TEXT NOT NULL,
    last_period INTEGER NOT NULL DEFAULT -1,
    challenge TEXT UNIQUE,
    deadline INTEGER,
    attempts INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    target_url TEXT NOT NULL CHECK (length(target_url) BETWEEN 1 AND 512),
    status TEXT NOT NULL CHECK (status IN ('created','stopped')),
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS owner ON records(user_id);
PRAGMA user_version = 1;
"""


def database():
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        if g.db.execute("PRAGMA user_version").fetchone()[0] == 0:
            g.db.executescript(SCHEMA)
    return g.db


def close_database(_error):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()
