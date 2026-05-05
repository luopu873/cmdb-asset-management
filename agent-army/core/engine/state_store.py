"""
状态存储 - SQLite 持久化任务、消息、项目状态
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import Task, TaskState, AgentRole, Message


DB_PATH = Path("/Users/luopu-b/workspace/cmdb/agent-army/state/cmdb_scheduler.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


class StateStore:
    """SQLite 状态存储"""

    def __init__(self, db_path: str = str(DB_PATH)):
        self.db = db_path
        self._init_tables()

    def _conn(self):
        conn = sqlite3.connect(self.db, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    title TEXT,
                    description TEXT,
                    phase TEXT,
                    assignee TEXT,
                    state TEXT DEFAULT 'pending',
                    deliverable_path TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    deadline TEXT,
                    history TEXT,
                    block_reason TEXT,
                    reject_reason TEXT,
                    retry_count INTEGER DEFAULT 0,
                    max_retries INTEGER DEFAULT 3,
                    metadata TEXT
                );
                CREATE TABLE IF NOT EXISTS messages (
                    msg_id TEXT PRIMARY KEY,
                    msg_type TEXT,
                    from_agent TEXT,
                    to_agent TEXT,
                    task_id TEXT,
                    phase TEXT,
                    payload TEXT,
                    created_at TEXT,
                    priority INTEGER,
                    retry_count INTEGER,
                    max_retries INTEGER,
                    deadline TEXT,
                    parent_msg_id TEXT
                );
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT,
                    requirement TEXT,
                    current_phase TEXT,
                    overall_state TEXT DEFAULT 'active',
                    created_at TEXT,
                    updated_at TEXT,
                    summary TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_task_state ON tasks(state);
                CREATE INDEX IF NOT EXISTS idx_task_phase ON tasks(phase);
                CREATE INDEX IF NOT EXISTS idx_msg_task ON messages(task_id);
            """)

    # ---------- Task 操作 ----------
    def save_task(self, task: Task):
        with self._conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO tasks VALUES (
                    :task_id, :title, :description, :phase, :assignee, :state,
                    :deliverable_path, :created_at, :updated_at, :deadline,
                    :history, :block_reason, :reject_reason, :retry_count,
                    :max_retries, :metadata
                )
            """, {
                **task.to_dict(),
                "history": json.dumps(task.history, ensure_ascii=False),
                "metadata": json.dumps(task.metadata, ensure_ascii=False),
            })

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
        if not row:
            return None
        return self._row_to_task(row)

    def list_tasks(self, state: Optional[TaskState] = None, phase: Optional[str] = None) -> list[Task]:
        sql = "SELECT * FROM tasks WHERE 1=1"
        params = []
        if state:
            sql += " AND state=?"
            params.append(state.value)
        if phase:
            sql += " AND phase=?"
            params.append(phase)
        sql += " ORDER BY created_at"
        with self._conn() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_task(r) for r in rows]

    def _row_to_task(self, row) -> Task:
        d = dict(row)
        d["history"] = json.loads(d["history"] or "[]")
        d["metadata"] = json.loads(d["metadata"] or "{}")
        d["retry_count"] = d.get("retry_count", 0) or 0
        d["max_retries"] = d.get("max_retries", 3) or 3
        return Task.from_dict(d)

    def update_task_state(self, task_id: str, new_state: TaskState, reason: str = ""):
        task = self.get_task(task_id)
        if not task:
            return
        task.transition(new_state, reason)
        self.save_task(task)

    # ---------- Message 存档 ----------
    def archive_message(self, msg: Message):
        with self._conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO messages VALUES (
                    :msg_id, :msg_type, :from_agent, :to_agent, :task_id,
                    :phase, :payload, :created_at, :priority, :retry_count,
                    :max_retries, :deadline, :parent_msg_id
                )
            """, {
                **msg.to_dict(),
                "payload": json.dumps(msg.payload, ensure_ascii=False),
            })

    # ---------- Project 操作 ----------
    def create_project(self, project_id: str, name: str, requirement: str):
        now = datetime.now().isoformat()
        with self._conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO projects VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (project_id, name, requirement, "调研", "active", now, now, ""))

    def get_project(self, project_id: str) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE project_id=?", (project_id,)
            ).fetchone()
        return dict(row) if row else None

    def update_project_phase(self, project_id: str, phase: str, summary: str = ""):
        with self._conn() as conn:
            conn.execute(
                "UPDATE projects SET current_phase=?, updated_at=?, summary=? WHERE project_id=?",
                (phase, datetime.now().isoformat(), summary, project_id)
            )

    def get_active_project(self) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE overall_state='active' ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None
