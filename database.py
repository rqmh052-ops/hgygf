from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import aiosqlite

from config import DB_PATH


def utc_now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS warnings (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (chat_id, user_id)
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS scheduled_messages (
                chat_id INTEGER PRIMARY KEY,
                message_text TEXT NOT NULL,
                interval_seconds INTEGER NOT NULL,
                next_run_at INTEGER NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS call_cooldowns (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                last_call_at INTEGER NOT NULL,
                PRIMARY KEY (chat_id, user_id)
            )
            """
        )

        await db.commit()


# ---------- Admins ----------

async def add_admin(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT OR IGNORE INTO admins(user_id) VALUES (?)",
            (user_id,),
        )
        await db.commit()
        return cur.rowcount > 0


async def remove_admin(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
        await db.commit()
        return cur.rowcount > 0


async def list_admins() -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM admins ORDER BY added_at ASC")
        rows = await cur.fetchall()
        return [int(row[0]) for row in rows]


async def is_admin(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM admins WHERE user_id = ? LIMIT 1", (user_id,))
        row = await cur.fetchone()
        return row is not None


# ---------- Warnings ----------

async def get_warning_count(chat_id: int, user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT count FROM warnings WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        )
        row = await cur.fetchone()
        return int(row[0]) if row else 0


async def increment_warning(chat_id: int, user_id: int) -> int:
    current = await get_warning_count(chat_id, user_id)
    new_value = current + 1

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO warnings(chat_id, user_id, count, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id, user_id)
            DO UPDATE SET count = excluded.count, updated_at = CURRENT_TIMESTAMP
            """,
            (chat_id, user_id, new_value),
        )
        await db.commit()

    return new_value


async def clear_warnings(chat_id: int, user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM warnings WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        )
        await db.commit()


# ---------- Scheduled messages ----------

async def get_schedule(chat_id: int) -> Optional[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT chat_id, message_text, interval_seconds, next_run_at, enabled, updated_at
            FROM scheduled_messages
            WHERE chat_id = ?
            """,
            (chat_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None


async def upsert_schedule(
    chat_id: int,
    message_text: str,
    interval_seconds: int,
    *,
    next_run_at: Optional[int] = None,
    enabled: int = 1,
) -> None:
    if next_run_at is None:
        next_run_at = utc_now_ts() + interval_seconds

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO scheduled_messages(chat_id, message_text, interval_seconds, next_run_at, enabled, updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id)
            DO UPDATE SET
                message_text = excluded.message_text,
                interval_seconds = excluded.interval_seconds,
                next_run_at = excluded.next_run_at,
                enabled = excluded.enabled,
                updated_at = CURRENT_TIMESTAMP
            """,
            (chat_id, message_text, interval_seconds, next_run_at, enabled),
        )
        await db.commit()


async def update_schedule_message(chat_id: int, message_text: str) -> None:
    schedule = await get_schedule(chat_id)
    if not schedule:
        await upsert_schedule(
            chat_id=chat_id,
            message_text=message_text,
            interval_seconds=0,
            next_run_at=utc_now_ts(),
            enabled=0,
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE scheduled_messages
            SET message_text = ?, updated_at = CURRENT_TIMESTAMP
            WHERE chat_id = ?
            """,
            (message_text, chat_id),
        )
        await db.commit()


async def update_schedule_interval(chat_id: int, interval_seconds: int) -> None:
    schedule = await get_schedule(chat_id)
    now = utc_now_ts()

    if not schedule:
        await upsert_schedule(
            chat_id=chat_id,
            message_text="",
            interval_seconds=interval_seconds,
            next_run_at=now + interval_seconds,
            enabled=0,
        )
        return

    next_run_at = now + interval_seconds
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE scheduled_messages
            SET interval_seconds = ?, next_run_at = ?, updated_at = CURRENT_TIMESTAMP
            WHERE chat_id = ?
            """,
            (interval_seconds, next_run_at, chat_id),
        )
        await db.commit()


async def set_schedule_enabled(chat_id: int, enabled: bool) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE scheduled_messages
            SET enabled = ?, updated_at = CURRENT_TIMESTAMP
            WHERE chat_id = ?
            """,
            (1 if enabled else 0, chat_id),
        )
        await db.commit()


async def delete_schedule(chat_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM scheduled_messages WHERE chat_id = ?", (chat_id,))
        await db.commit()


async def get_due_schedules(now_ts: int) -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT chat_id, message_text, interval_seconds, next_run_at, enabled
            FROM scheduled_messages
            WHERE enabled = 1 AND next_run_at <= ?
            ORDER BY next_run_at ASC
            """,
            (now_ts,),
        )
        rows = await cur.fetchall()
        return [dict(row) for row in rows]


async def bump_schedule(chat_id: int, interval_seconds: int, next_run_at: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE scheduled_messages
            SET next_run_at = ?, updated_at = CURRENT_TIMESTAMP
            WHERE chat_id = ?
            """,
            (next_run_at, chat_id),
        )
        await db.commit()


# ---------- Call cooldowns ----------

async def get_last_call_at(chat_id: int, user_id: int) -> Optional[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT last_call_at
            FROM call_cooldowns
            WHERE chat_id = ? AND user_id = ?
            """,
            (chat_id, user_id),
        )
        row = await cur.fetchone()
        return int(row[0]) if row else None


async def set_last_call_at(chat_id: int, user_id: int, ts: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO call_cooldowns(chat_id, user_id, last_call_at)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id, user_id)
            DO UPDATE SET last_call_at = excluded.last_call_at
            """,
            (chat_id, user_id, ts),
        )
        await db.commit()
