from __future__ import annotations

from datetime import datetime, timezone, timedelta
from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import Message

from auth import is_staff
from config import WARN_LIMIT, WARN_MUTE_SECONDS, WARN_PUNISHMENT
from database import clear_warnings, get_warning_count, increment_warning
from moderation import muted_permissions
from utils import format_seconds, get_reply_target_user

router = Router()


async def _must_be_staff(message: Message) -> bool:
    if not message.from_user:
        return False
    return await is_staff(message.from_user.id)


async def _apply_punishment(bot: Bot, message: Message, user_id: int) -> str:
    punishment = WARN_PUNISHMENT.lower()

    if punishment == "ban":
        await bot.ban_chat_member(message.chat.id, user_id)
        return "ban"
    if punishment == "mute_permanent":
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user_id,
            permissions=muted_permissions(),
        )
        return "mute_permanent"
    if punishment == "mute_1h":
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user_id,
            permissions=muted_permissions(),
            until_date=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        return "mute_1h"
    if punishment == "mute_6h":
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user_id,
            permissions=muted_permissions(),
            until_date=datetime.now(timezone.utc) + timedelta(seconds=WARN_MUTE_SECONDS),
        )
        return "mute_6h"

    await bot.restrict_chat_member(
        chat_id=message.chat.id,
        user_id=user_id,
        permissions=muted_permissions(),
        until_date=datetime.now(timezone.utc) + timedelta(seconds=WARN_MUTE_SECONDS),
    )
    return "mute_6h"


@router.message(Command("warn"))
async def warn_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = get_reply_target_user(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد إنذاره.")
        return

    try:
        new_count = await increment_warning(message.chat.id, target.id)

        if new_count < WARN_LIMIT:
            await message.reply(f"تم إنذار {target.full_name}. الإنذارات الحالية: {new_count}/{WARN_LIMIT}.")
            return

        punishment = await _apply_punishment(bot, message, target.id)
        await clear_warnings(message.chat.id, target.id)

        if punishment == "ban":
            await message.reply(f"تم تجاوز الحد، وتم حظر {target.full_name} تلقائيًا.")
        elif punishment == "mute_permanent":
            await message.reply(f"تم تجاوز الحد، وتم كتم {target.full_name} كتمًا نهائيًا.")
        else:
            await message.reply(
                f"تم تجاوز الحد، وتم كتم {target.full_name} تلقائيًا لمدة {format_seconds(WARN_MUTE_SECONDS)}."
            )
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر تنفيذ العقوبة التلقائية. تأكد من صلاحيات البوت.")


@router.message(Command("warnings"))
async def warnings_handler(message: Message):
    if not await _must_be_staff(message):
        return

    target = get_reply_target_user(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد معرفة إنذاراته.")
        return

    count = await get_warning_count(message.chat.id, target.id)
    await message.reply(f"إنذارات {target.full_name}: {count}/{WARN_LIMIT}.")


@router.message(Command("clearwarns"))
async def clearwarns_handler(message: Message):
    if not await _must_be_staff(message):
        return

    target = get_reply_target_user(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد تصفير إنذاراته.")
        return

    await clear_warnings(message.chat.id, target.id)
    await message.reply(f"تم تصفير إنذارات {target.full_name}.")


@router.message(Command("unwarn"))
async def unwarn_alias_handler(message: Message):
    await clearwarns_handler(message)
