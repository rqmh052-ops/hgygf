from __future__ import annotations

from datetime import datetime, timezone, timedelta

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import ChatPermissions, Message

from auth import is_staff
from utils import format_seconds, get_reply_target_user, parse_duration

router = Router()


def muted_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
    )


def unmuted_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )


async def _must_be_staff(message: Message) -> bool:
    user = message.from_user
    if not user:
        return False
    return await is_staff(user.id)


def _reply_target_or_fail(message: Message):
    target = get_reply_target_user(message)
    return target


@router.message(Command("ban"))
async def ban_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = _reply_target_or_fail(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد حظره.")
        return

    try:
        await bot.ban_chat_member(message.chat.id, target.id)
        await message.reply(f"تم حظر {target.full_name}.")
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر تنفيذ الحظر. تأكد من أن البوت أدمن وصلاحياته كاملة.")


@router.message(Command("kick"))
async def kick_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = _reply_target_or_fail(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد طرده.")
        return

    try:
        await bot.ban_chat_member(message.chat.id, target.id)
        await bot.unban_chat_member(message.chat.id, target.id)
        await message.reply(f"تم طرد {target.full_name}.")
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر تنفيذ الطرد. تأكد من أن البوت أدمن وصلاحياته كاملة.")


@router.message(Command("mute"))
async def mute_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = _reply_target_or_fail(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد كتمه.")
        return

    parts = (message.text or "").split(maxsplit=1)
    duration_seconds = None
    if len(parts) > 1:
        duration_seconds = parse_duration(parts[1])

    try:
        until_date = None
        if duration_seconds:
            until_date = datetime.now(timezone.utc) + timedelta(seconds=duration_seconds)

        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target.id,
            permissions=muted_permissions(),
            until_date=until_date,
        )

        if duration_seconds:
            await message.reply(f"تم كتم {target.full_name} لمدة {format_seconds(duration_seconds)}.")
        else:
            await message.reply(f"تم كتم {target.full_name} كتمًا دائمًا.")
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر تنفيذ الكتم. تأكد من أن البوت أدمن وصلاحياته كاملة.")


@router.message(Command("unmute"))
async def unmute_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = _reply_target_or_fail(message)
    if not target:
        await message.reply("ارفع الأمر بالرد على العضو المراد فك كتمه.")
        return

    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target.id,
            permissions=unmuted_permissions(),
        )
        await message.reply(f"تم فك الكتم عن {target.full_name}.")
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر فك الكتم. تأكد من أن البوت أدمن وصلاحياته كاملة.")


@router.message(Command("unban"))
async def unban_handler(message: Message, bot: Bot):
    if not await _must_be_staff(message):
        return

    target = get_reply_target_user(message)
    if not target:
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip().isdigit():
            await message.reply("ارفع الأمر بالرد على العضو أو أرسل /unban user_id")
            return
        target_id = int(parts[1].strip())
        target_name = f"ID {target_id}"
    else:
        target_id = target.id
        target_name = target.full_name

    try:
        await bot.unban_chat_member(message.chat.id, target_id, only_if_banned=True)
        await message.reply(f"تم فك الحظر عن {target_name}.")
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.reply("تعذر فك الحظر. تأكد من أن البوت أدمن وصلاحياته كاملة.")
