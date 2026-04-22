from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message

from auth import is_staff
from config import DEFAULT_SCHEDULE_INTERVAL_SECONDS, SCHEDULER_TICK_SECONDS
from database import (
    bump_schedule,
    delete_schedule,
    get_due_schedules,
    get_schedule,
    set_schedule_enabled,
    update_schedule_interval,
    update_schedule_message,
    upsert_schedule,
    utc_now_ts,
)
from utils import format_seconds, get_reply_target_user, parse_duration

router = Router()


async def _must_be_staff(message: Message) -> bool:
    if not message.from_user:
        return False
    return await is_staff(message.from_user.id)


def _schedule_summary(schedule: dict | None) -> str:
    if not schedule:
        return "لا يوجد إعداد رسالة دورية حاليًا."

    status = "مفعلة" if int(schedule["enabled"]) == 1 else "متوقفة"
    next_run = int(schedule["next_run_at"])
    interval = int(schedule["interval_seconds"])
    message_text = schedule["message_text"]

    return (
        f"الحالة: {status}\n"
        f"الفاصل: {format_seconds(interval)}\n"
        f"الإرسال القادم: {datetime.fromtimestamp(next_run, timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"النص:\n{message_text}"
    )


@router.message(Command("setauto"))
async def setauto_handler(message: Message):
    if not await _must_be_staff(message):
        return

    if not message.reply_to_message:
        await message.reply("ارفع الأمر بالرد على الرسالة التي تريد تكرارها.")
        return

    target_text = message.reply_to_message.html_text or message.reply_to_message.text or message.reply_to_message.caption
    if not target_text:
        await message.reply("الرسالة المردود عليها فارغة.")
        return

    schedule = await get_schedule(message.chat.id)
    interval = DEFAULT_SCHEDULE_INTERVAL_SECONDS if not schedule else int(schedule["interval_seconds"] or DEFAULT_SCHEDULE_INTERVAL_SECONDS)
    await upsert_schedule(
        chat_id=message.chat.id,
        message_text=target_text,
        interval_seconds=interval,
        enabled=1,
    )
    await message.reply("تم حفظ الرسالة الدورية وتفعيلها.")


@router.message(Command("setinterval"))
async def setinterval_handler(message: Message):
    if not await _must_be_staff(message):
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("اكتب: /setinterval 6h أو /setinterval 30m")
        return

    seconds = parse_duration(parts[1].strip())
    if not seconds or seconds < 60:
        await message.reply("الفاصل غير صحيح. الحد الأدنى دقيقة واحدة.")
        return

    schedule = await get_schedule(message.chat.id)
    if schedule:
        await update_schedule_interval(message.chat.id, seconds)
    else:
        await upsert_schedule(
            chat_id=message.chat.id,
            message_text="",
            interval_seconds=seconds,
            next_run_at=utc_now_ts() + seconds,
            enabled=0,
        )

    await message.reply(f"تم ضبط الفاصل الزمني إلى {format_seconds(seconds)}.")


@router.message(Command("schedule"))
async def schedule_status_handler(message: Message):
    if not await _must_be_staff(message):
        return

    schedule = await get_schedule(message.chat.id)
    await message.reply(_schedule_summary(schedule))


@router.message(Command("enableauto"))
async def enableauto_handler(message: Message):
    if not await _must_be_staff(message):
        return

    schedule = await get_schedule(message.chat.id)
    if not schedule:
        await message.reply("لا يوجد إعداد رسالة دورية لتفعيله.")
        return

    await set_schedule_enabled(message.chat.id, True)
    await message.reply("تم تفعيل الرسالة الدورية.")


@router.message(Command("disableauto"))
async def disableauto_handler(message: Message):
    if not await _must_be_staff(message):
        return

    schedule = await get_schedule(message.chat.id)
    if not schedule:
        await message.reply("لا يوجد إعداد رسالة دورية لتعطيله.")
        return

    await set_schedule_enabled(message.chat.id, False)
    await message.reply("تم إيقاف الرسالة الدورية.")


@router.message(Command("clearauto"))
async def clearauto_handler(message: Message):
    if not await _must_be_staff(message):
        return

    await delete_schedule(message.chat.id)
    await message.reply("تم حذف الرسالة الدورية بالكامل.")


async def scheduler_loop(bot: Bot) -> None:
    while True:
        now = utc_now_ts()
        due_rows = await get_due_schedules(now)

        for row in due_rows:
            chat_id = int(row["chat_id"])
            message_text = row["message_text"]
            interval = int(row["interval_seconds"])
            next_run_at = int(row["next_run_at"])

            try:
                await bot.send_message(chat_id, message_text, parse_mode="HTML")
            except Exception:
                # Intentionally silent: no logs requested.
                continue

            next_run = max(now, next_run_at) + interval
            await bump_schedule(chat_id, interval, next_run)

        await asyncio.sleep(SCHEDULER_TICK_SECONDS)


def start_scheduler(bot: Bot) -> asyncio.Task:
    return asyncio.create_task(scheduler_loop(bot))
