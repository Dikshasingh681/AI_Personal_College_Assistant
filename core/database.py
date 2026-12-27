"""All reading and writing of the SQLite database (data/college.db)."""

import json
import sqlite3
from contextlib import contextmanager

from core.config import DATA_DIR, DB_PATH

# ---------- Table definitions ----------
SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL DEFAULT 'New chat',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    role        TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT    NOT NULL,          -- stored as JSON
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    subject     TEXT,
    type        TEXT    NOT NULL DEFAULT 'Assignment',   -- Assignment / Exam / Other
    due_date    TEXT    NOT NULL,                        -- YYYY-MM-DD
    priority    TEXT    NOT NULL DEFAULT 'Medium',       -- High / Medium / Low
    status      TEXT    NOT NULL DEFAULT 'pending'       -- pending / done
);

CREATE TABLE IF NOT EXISTS timetable (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL,          -- Monday ... Saturday
    start_time  TEXT    NOT NULL,          -- HH:MM
    end_time    TEXT    NOT NULL,          -- HH:MM
    subject     TEXT    NOT NULL,
    room        TEXT,
    type        TEXT    NOT NULL DEFAULT 'Lecture'       -- Lecture / Lab / Tutorial
);

CREATE TABLE IF NOT EXISTS documents (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    filename     TEXT    NOT NULL,         -- original name, e.g. DBMS_notes.pdf
    stored_path  TEXT    NOT NULL,         -- where the file is saved in data/uploads/
    file_type    TEXT    NOT NULL,         -- pdf / image / text / word / powerpoint
    subject      TEXT,
    uploaded_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


# ---------- Connection helper ----------
@contextmanager
def get_connection():
    """Open the database, hand it to the caller, then save and close it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row            # rows behave like dictionaries
    conn.execute("PRAGMA foreign_keys = ON")  # needed for ON DELETE CASCADE
    try:
        yield conn
        conn.commit()                          # save changes if all went well
    except Exception:
        conn.rollback()                        # undo changes if something failed
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create the data folder and all tables (safe to run every time)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA)


# ---------- Chats ----------
def create_chat(title: str = "New chat") -> int:
    """Start a new conversation and return its id."""
    with get_connection() as conn:
        cur = conn.execute("INSERT INTO chats (title) VALUES (?)", (title,))
        return cur.lastrowid


def list_chats() -> list[dict]:
    """All chats, the most recently used first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.title, c.created_at,
                   COALESCE(MAX(m.created_at), c.created_at) AS last_active
            FROM chats c
            LEFT JOIN chat_messages m ON m.chat_id = c.id
            GROUP BY c.id
            ORDER BY last_active DESC, c.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def rename_chat(chat_id: int, title: str) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE chats SET title = ? WHERE id = ?", (title, chat_id))


def delete_chat(chat_id: int) -> None:
    """Delete a chat and (through ON DELETE CASCADE) all its messages."""
    with get_connection() as conn:
        conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))


def add_message(chat_id: int, role: str, content) -> None:
    """Save one message. `content` can be plain text or a list of content blocks."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO chat_messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, role, json.dumps(content)),
        )


def get_messages(chat_id: int) -> list[dict]:
    """All messages of one chat, oldest first, as {"role": ..., "content": ...}."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT role, content FROM chat_messages WHERE chat_id = ? ORDER BY id",
            (chat_id,),
        ).fetchall()
    return [{"role": row["role"], "content": json.loads(row["content"])} for row in rows]


# ---------- Tasks ----------
def add_task(title: str, subject: str, task_type: str, due_date: str, priority: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (title, subject, type, due_date, priority) VALUES (?, ?, ?, ?, ?)",
            (title, subject, task_type, due_date, priority),
        )
        return cur.lastrowid


def list_tasks(status: str | None = None) -> list[dict]:
    """All tasks (or only 'pending' / 'done' ones), nearest due date first."""
    with get_connection() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY due_date", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY due_date").fetchall()
    return [dict(row) for row in rows]


def set_task_status(task_id: int, status: str) -> None:
    """Mark a task 'done' or back to 'pending'."""
    with get_connection() as conn:
        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))


def delete_task(task_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))


# ---------- Timetable ----------
def add_class(day: str, start_time: str, end_time: str, subject: str,
              room: str = "", class_type: str = "Lecture") -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO timetable (day, start_time, end_time, subject, room, type) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (day, start_time, end_time, subject, room, class_type),
        )
        return cur.lastrowid


def get_timetable(day: str | None = None) -> list[dict]:
    """All classes (or one day's classes), sorted by start time."""
    with get_connection() as conn:
        if day:
            rows = conn.execute(
                "SELECT * FROM timetable WHERE day = ? ORDER BY start_time", (day,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM timetable ORDER BY start_time").fetchall()
    return [dict(row) for row in rows]


def find_clash(day: str, start_time: str, end_time: str) -> dict | None:
    """The first saved class that overlaps this time on the same day, or None."""
    with get_connection() as conn:
        row = conn.execute(
            # Two classes overlap if each one starts before the other one ends
            "SELECT * FROM timetable WHERE day = ? AND start_time < ? AND end_time > ? "
            "ORDER BY start_time LIMIT 1",
            (day, end_time, start_time),
        ).fetchone()
    return dict(row) if row else None


def delete_class(class_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM timetable WHERE id = ?", (class_id,))


# ---------- Documents ----------
def add_document(filename: str, stored_path: str, file_type: str, subject: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, stored_path, file_type, subject) VALUES (?, ?, ?, ?)",
            (filename, stored_path, file_type, subject),
        )
        return cur.lastrowid


def list_documents() -> list[dict]:
    """All uploaded documents, newest first."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


def get_document(doc_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


def delete_document(doc_id: int) -> None:
    """Remove the database record (the file itself is deleted by core/documents.py)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
