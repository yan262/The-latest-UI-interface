import sqlite3
import uuid

from database import utc_now


class AuditLogRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def record_event(
        self,
        *,
        user_id: str | None,
        username: str,
        role: str,
        module: str,
        action: str,
        status: str,
        detail: str,
    ) -> None:
        self.connection.execute(
            """
            insert into audit_logs (
                id, timestamp, user_id, username, role, module, action, status, detail
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), utc_now(), user_id, username, role, module, action, status, detail),
        )
