import sqlite3
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def user_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    value = dict(row)
    value["enabled"] = bool(value["enabled"])
    return value


class UserRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_by_id(self, user_id: str) -> dict | None:
        row = self.connection.execute("select * from users where id = ?", (user_id,)).fetchone()
        return user_from_row(row)

    def find_by_username_and_role(self, username: str, role: str) -> dict | None:
        row = self.connection.execute(
            "select * from users where lower(username) = lower(?) and role = ?",
            (username.strip(), role),
        ).fetchone()
        return user_from_row(row)

    def update_last_login(self, user_id: str) -> dict | None:
        self.connection.execute(
            "update users set last_login_at = ?, updated_at = ? where id = ?",
            (_now(), _now(), user_id),
        )
        self.connection.commit()
        return self.find_by_id(user_id)

    def set_enabled(self, user_id: str, enabled: bool) -> dict | None:
        self.connection.execute(
            "update users set enabled = ?, updated_at = ? where id = ?",
            (1 if enabled else 0, _now(), user_id),
        )
        self.connection.commit()
        return self.find_by_id(user_id)
