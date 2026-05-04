from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from .db import get_conn

@dataclass
class TaskCreate:
    title: str
    description: str = ""
    priority: str = "P3"
    due_date: str | None = None
    snooze_until: str | None = None
    tags: list[str] | None = None
    source: str = "telegram"
    created_by: str = "telegram"

class TaskRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _row_to_task(self, row) -> dict[str, Any]:
        data = dict(row)
        data["tags"] = json.loads(data.pop("tags_json", "[]"))
        return data

    def _get_task_with_conn(self, conn, task_id: int) -> dict[str, Any]:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"Task {task_id} not found")
        return self._row_to_task(row)

    def _log_event(self, conn, task_id: int, event_type: str, payload: dict[str, Any]) -> None:
        conn.execute(
            "INSERT INTO task_events(task_id, event_type, payload_json) VALUES (?, ?, ?)",
            (task_id, event_type, json.dumps(payload, ensure_ascii=False)),
        )

    def create_task(self, task: TaskCreate) -> dict[str, Any]:
        conn = get_conn(self.db_path)
        try:
            cur = conn.execute(
                '''INSERT INTO tasks (
                    title, description, status, priority, due_date, snooze_until,
                    tags_json, source, created_by, updated_by
                ) VALUES (?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?)''',
                (
                    task.title,
                    task.description,
                    task.priority,
                    task.due_date,
                    task.snooze_until,
                    json.dumps(task.tags or [], ensure_ascii=False),
                    task.source,
                    task.created_by,
                    task.created_by,
                ),
            )
            task_id = int(cur.lastrowid)
            self._log_event(conn, task_id, "created", {
                "title": task.title,
                "priority": task.priority,
                "due_date": task.due_date,
                "tags": task.tags or [],
            })
            conn.commit()
            return self._get_task_with_conn(conn, task_id)
        finally:
            conn.close()

    def get_task(self, task_id: int) -> dict[str, Any]:
        conn = get_conn(self.db_path)
        try:
            return self._get_task_with_conn(conn, task_id)
        finally:
            conn.close()

    def list_tasks(self, status: str = "pending", due_today_only: bool = False, limit: int = 20) -> list[dict[str, Any]]:
        conn = get_conn(self.db_path)
        try:
            sql = "SELECT * FROM tasks WHERE ((? = 'all') OR (status = ?))"
            params: list[Any] = [status, status]
            if due_today_only:
                sql += " AND due_date = date('now', 'localtime')"
            elif status == "pending":
                sql += " AND (snooze_until IS NULL OR snooze_until <= date('now', 'localtime'))"
            sql += '''
                ORDER BY
                  CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 4 END,
                  COALESCE(due_date, '9999-12-31'),
                  id DESC
                LIMIT ?
            '''
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_task(r) for r in rows]
        finally:
            conn.close()

    def update_status(self, task_id: int, status: str, updated_by: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        conn = get_conn(self.db_path)
        try:
            self._get_task_with_conn(conn, task_id)
            if status == "done":
                conn.execute(
                    "UPDATE tasks SET status = ?, completed_at = datetime('now'), updated_by = ? WHERE id = ?",
                    (status, updated_by, task_id),
                )
            else:
                conn.execute(
                    "UPDATE tasks SET status = ?, updated_by = ? WHERE id = ?",
                    (status, updated_by, task_id),
                )
            self._log_event(conn, task_id, f"status_changed:{status}", extra or {})
            conn.commit()
            return self._get_task_with_conn(conn, task_id)
        finally:
            conn.close()

    def snooze(self, task_id: int, until: str, updated_by: str) -> dict[str, Any]:
        conn = get_conn(self.db_path)
        try:
            self._get_task_with_conn(conn, task_id)
            conn.execute(
                "UPDATE tasks SET status = 'snooze', snooze_until = ?, updated_by = ? WHERE id = ?",
                (until, updated_by, task_id),
            )
            self._log_event(conn, task_id, "snoozed", {"until": until})
            conn.commit()
            return self._get_task_with_conn(conn, task_id)
        finally:
            conn.close()

    def dashboard(self) -> dict[str, Any]:
        conn = get_conn(self.db_path)
        try:
            counts = {r["status"]: r["cnt"] for r in conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM tasks GROUP BY status"
            ).fetchall()}
            due_today = conn.execute(
                """SELECT COUNT(*) AS cnt
                FROM tasks
                WHERE status = 'pending'
                  AND due_date = date('now', 'localtime')
                  AND (snooze_until IS NULL OR snooze_until <= date('now', 'localtime'))"""
            ).fetchone()["cnt"]
            overdue = conn.execute(
                """SELECT COUNT(*) AS cnt
                FROM tasks
                WHERE status = 'pending'
                  AND due_date IS NOT NULL
                  AND due_date < date('now', 'localtime')
                  AND (snooze_until IS NULL OR snooze_until <= date('now', 'localtime'))"""
            ).fetchone()["cnt"]
            return {"counts": counts, "due_today": due_today, "overdue": overdue}
        finally:
            conn.close()
