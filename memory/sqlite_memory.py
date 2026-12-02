import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "autofounder.db"

def _connect():
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.execute("PRAGMA journal_mode=WAL")
    return connection

def _initialize():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business TEXT,
                report TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business TEXT NOT NULL,
                started_at TEXT,
                trace_json TEXT,
                final_answer TEXT
            )
        """)

_initialize()

def save_project(business, report):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO projects (business, report) VALUES (?, ?)",
            (business, report)
        )

def get_projects(limit=50):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM projects ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()

def save_execution(business, started_at, trace, final_answer):
    with _connect() as conn:
        conn.execute(
            """INSERT INTO executions
               (business, started_at, trace_json, final_answer)
               VALUES (?, ?, ?, ?)""",
            (business, started_at, json.dumps(trace, ensure_ascii=False), final_answer)
        )

def get_recent_executions(limit=20):
    with _connect() as conn:
        rows = conn.execute(
            """SELECT id, business, started_at, trace_json, final_answer
               FROM executions ORDER BY id DESC LIMIT ?""",
            (int(limit),)
        ).fetchall()
    return [
        {"id": row[0], "business": row[1], "started_at": row[2],
         "trace": json.loads(row[3] or "[]"), "final_answer": row[4]}
        for row in rows
    ]
