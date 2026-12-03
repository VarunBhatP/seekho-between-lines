from contextlib import contextmanager
from pathlib import Path
import sqlite3


DB_PATH = Path(__file__).with_name("chats.sqlite3")


@contextmanager
def database():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def initialize():
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL,
                analysis TEXT NOT NULL,
                finished INTEGER NOT NULL DEFAULT 0,
                evidence INTEGER,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS messages (
                attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                PRIMARY KEY (attempt_id, position)
            );
        """)


def save_attempt(question, analysis, opening, attempt_id=None):
    with database() as db:
        if attempt_id is None:
            attempt_id = db.execute(
                "INSERT INTO attempts (question, analysis) VALUES (?, ?)",
                (question, analysis),
            ).lastrowid
        else:
            updated = db.execute(
                """UPDATE attempts SET question = ?, analysis = ?, finished = 0,
                   evidence = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                (question, analysis, attempt_id),
            )
            if not updated.rowcount:
                raise ValueError("This attempt was deleted. Start a new attempt.")
            db.execute("DELETE FROM messages WHERE attempt_id = ?", (attempt_id,))
        db.execute(
            "INSERT INTO messages VALUES (?, 0, 'assistant', ?)", (attempt_id, opening)
        )
    return attempt_id


def list_attempts():
    with database() as db:
        return db.execute(
            """SELECT id, question, finished, updated_at FROM attempts
               ORDER BY updated_at DESC, id DESC"""
        ).fetchall()


def load_attempt(attempt_id):
    with database() as db:
        db.execute("BEGIN")
        attempt = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
        if attempt is None:
            return None
        messages = db.execute(
            "SELECT role, content FROM messages WHERE attempt_id = ? ORDER BY position",
            (attempt_id,),
        )
        return attempt, [dict(message) for message in messages]


def save_reply(attempt_id, position, reply, message, finished, evidence):
    with database() as db:
        updated = db.execute(
            """UPDATE attempts SET finished = ?, evidence = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND (SELECT COUNT(*) FROM messages WHERE attempt_id = ?) = ?""",
            (finished, evidence, attempt_id, attempt_id, position),
        )
        if not updated.rowcount:
            raise ValueError("This saved chat changed in another tab. Reopen it before replying.")
        db.executemany(
            "INSERT INTO messages VALUES (?, ?, ?, ?)",
            [(attempt_id, position, "user", reply),
             (attempt_id, position + 1, "assistant", message)],
        )


def delete_attempt(attempt_id):
    with database() as db:
        db.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
