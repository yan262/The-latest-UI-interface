import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app_config import get_settings
from security import hash_password


SCHEMA_SQL = """
create table if not exists users (
    id text primary key,
    username text not null unique,
    display_name text not null,
    role text not null check (role in ('doctor', 'admin')),
    department text not null,
    password_hash text not null,
    enabled integer not null default 1,
    created_at text not null,
    updated_at text not null,
    last_login_at text
);

create table if not exists audit_logs (
    id text primary key,
    timestamp text not null,
    user_id text,
    username text not null,
    role text not null,
    module text not null,
    action text not null,
    status text not null,
    detail text not null
);
"""


SEED_USERS = [
    ("user-admin", "admin", "System Admin", "admin", "Administration"),
    ("user-doctor", "doctor", "Screening Doctor", "doctor", "Gynecology"),
]

SHARED_MEMORY_URI = "file:colposcreen_shared?mode=memory&cache=shared"
_memory_keeper: sqlite3.Connection | None = None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_database(database_path: str | None = None) -> sqlite3.Connection:
    path = database_path or get_settings().database_path
    if path == ":memory:":
        global _memory_keeper
        if _memory_keeper is None:
            _memory_keeper = sqlite3.connect(SHARED_MEMORY_URI, uri=True)
        connection = sqlite3.connect(SHARED_MEMORY_URI, uri=True)
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("pragma foreign_keys = on")
    return connection


def initialize_database(database_path: str | None = None) -> None:
    with connect_database(database_path) as connection:
        connection.executescript(SCHEMA_SQL)
        seed_users(connection)
        connection.commit()


def seed_users(connection: sqlite3.Connection) -> None:
    now = utc_now()
    for user_id, username, display_name, role, department in SEED_USERS:
        connection.execute(
            """
            insert or ignore into users (
                id, username, display_name, role, department, password_hash,
                enabled, created_at, updated_at, last_login_at
            ) values (?, ?, ?, ?, ?, ?, 1, ?, ?, null)
            """,
            (user_id, username, display_name, role, department, hash_password("123456"), now, now),
        )
