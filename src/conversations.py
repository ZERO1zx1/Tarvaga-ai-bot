import sqlite3
import time
from contextlib import closing

from src.config import CONVERSATION_DB_PATH

CONVERSATION_TTL_SEC = 15 * 60
CONVERSATION_MAX_MESSAGES = 10


def _open_db() -> sqlite3.Connection:
    connection = sqlite3.connect(CONVERSATION_DB_PATH, timeout=5)
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS conversation_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at REAL NOT NULL
        )"""
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_conversation_scope_time "
        "ON conversation_messages(guild_id, channel_id, user_id, created_at)"
    )
    return connection


def load_history(guild_id: int, channel_id: int, user_id: int) -> list[dict[str, str]]:
    now = time.time()
    with closing(_open_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (now - CONVERSATION_TTL_SEC,),
        )
        rows = connection.execute(
            """SELECT role, content FROM (
                   SELECT id, role, content FROM conversation_messages
                   WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                   ORDER BY id DESC LIMIT ?
               ) ORDER BY id""",
            (guild_id, channel_id, user_id, CONVERSATION_MAX_MESSAGES),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in rows]


def save_turn(
    guild_id: int,
    channel_id: int,
    user_id: int,
    question: str,
    answer: str,
) -> None:
    now = time.time()
    with closing(_open_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (now - CONVERSATION_TTL_SEC,),
        )
        connection.executemany(
            """INSERT INTO conversation_messages
               (guild_id, channel_id, user_id, role, content, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [
                (guild_id, channel_id, user_id, "user", question, now),
                (guild_id, channel_id, user_id, "assistant", answer, now),
            ],
        )
        connection.execute(
            """DELETE FROM conversation_messages
               WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                 AND id NOT IN (
                     SELECT id FROM conversation_messages
                     WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                     ORDER BY id DESC LIMIT ?
                 )""",
            (guild_id, channel_id, user_id, guild_id, channel_id, user_id, CONVERSATION_MAX_MESSAGES),
        )


def purge_expired() -> None:
    with closing(_open_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (time.time() - CONVERSATION_TTL_SEC,),
        )


def clear_history(guild_id: int, channel_id: int, user_id: int) -> None:
    with closing(_open_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE guild_id = ? AND channel_id = ? AND user_id = ?",
            (guild_id, channel_id, user_id),
        )
