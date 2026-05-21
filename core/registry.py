import sqlite3
import json
import os
from pathlib import Path
from .models import Tool, AuditEvent

DB_PATH = Path(__file__).parent.parent / "serval.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tools (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                input_schema TEXT NOT NULL,
                handler_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_events (
                id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                action TEXT NOT NULL,
                tool_id TEXT,
                user TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                inputs TEXT NOT NULL,
                result TEXT NOT NULL
            )
        """)


def register_tool(tool: Tool) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO tools VALUES (?,?,?,?,?,?,?)",
            (tool.id, tool.name, tool.description,
             json.dumps(tool.input_schema), tool.handler_path,
             tool.status, tool.created_at)
        )


def approve_tool(tool_id: str) -> bool:
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE tools SET status='approved' WHERE id=?", (tool_id,)
        )
        return cur.rowcount > 0


def get_tool(tool_id: str) -> Tool | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tools WHERE id=?", (tool_id,)).fetchone()
    if not row:
        return None
    return _row_to_tool(row)


def list_tools(status: str | None = None) -> list[Tool]:
    with _connect() as conn:
        if status:
            rows = conn.execute("SELECT * FROM tools WHERE status=? ORDER BY created_at", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tools ORDER BY created_at").fetchall()
    return [_row_to_tool(r) for r in rows]


def log_audit_event(event: AuditEvent) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO audit_events VALUES (?,?,?,?,?,?,?,?)",
            (event.id, event.agent, event.action, event.tool_id,
             event.user, event.timestamp, json.dumps(event.inputs), json.dumps(event.result))
        )


def get_audit_log(n: int = 20) -> list[AuditEvent]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT ?", (n,)
        ).fetchall()
    return [_row_to_audit(r) for r in rows]


def _row_to_tool(row: sqlite3.Row) -> Tool:
    return Tool(
        id=row["id"], name=row["name"], description=row["description"],
        input_schema=json.loads(row["input_schema"]),
        handler_path=row["handler_path"], status=row["status"],
        created_at=row["created_at"]
    )


def _row_to_audit(row: sqlite3.Row) -> AuditEvent:
    return AuditEvent(
        id=row["id"], agent=row["agent"], action=row["action"],
        tool_id=row["tool_id"], user=row["user"], timestamp=row["timestamp"],
        inputs=json.loads(row["inputs"]), result=json.loads(row["result"])
    )
