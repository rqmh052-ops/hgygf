from __future__ import annotations

from collections import defaultdict, deque
from time import time

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message

from auth import is_staff
from config import (
    ANTI_LINKS_ENABLED,
    ANTI_LONG_MESSAGES_ENABLED,
    ANTI_SPAM_ENABLED,
    CALL_COOLDOWN_SECONDS,
    CALL_TRIGGER,
    MAX_MESSAGE_LENGTH,
    SPAM_MAX_MESSAGES,
    SPAM_WINDOW_SECONDS,
)
from database import increment_warning, get_last_call_at, set_last_call_at
from utils import build_message_link, extract_message_text, is_link, normalize_text

router = Router()

# In-memory anti-spam trackers
_message_times = defaultdict(lambda: deque(maxlen=20))
_last_text = {}
_last_text_time = {}


async def _is_exempt(message: Message) -> bool:
    if not message.from_user:
        return True
    return await is_staff(message.from_user.id)


async def _safe_delete(message: Message) -> bool:
    try:
        await message.delete()
        return True
    except (TelegramBadRequest, TelegramForbiddenError):
        return False


async def _punish_violation(message: Message, reason: str) -> None:
    if not message.from_user:
        return

    await increment_warning(message.chat.id, message.from_user.id)

    # Delete the message immediately.
    deleted = await _safe_delete(message)
    if not deleted:
        return

    # Keep notifications short and local to the chat.
    try:
        await message.answer(f"تم حذف الرسالة بسبب {reason}.")
    except (TelegramBadRequest, TelegramForbiddenError):
        pass


@router.message()
async def protection_handler(message: Message, bot: Bot):
    if message.chat.type not in ("group", "supergroup"):
        return

    if not message.from_user:
        return

    if await _is_exempt(message):
        return

    text = extract_message_text(message)
    if not text:
        return

    # Call / nidaya system.
    if text.strip() == CALL_TRIGGER:
        now = int(time())
        last_call = await get_last_call_at(message.chat.id, message.from_user.id)
        if last_call and now - last_call < CALL_COOLDOWN_SECONDS:
            await _safe_delete(message)
            return

        await set_last_call_at(message.chat.id, message.from_user.id, now)
        await _safe_delete(message)

        link = build_message_link(message.chat.id, message.message_id)
        source = f"\nالرابط: {link}" if link else ""
        sender = f"{message.from_user.full_name} (@{message.from_user.username})" if message.from_user.username else message.from_user.full_name
        alert_text = (
            f"يوجد نداء جديد داخل المجموعة.\n"
            f"المرسل: {sender}\n"
            f"المجموعة: {message.chat.title or message.chat.id}\n"
            f"النص: {text}{source}"
        )

        # Notify every admin who started the bot in private.
        # If one admin blocks the bot, the rest still receive the alert.
        # No logs, no extra noise in the group.
        from config import OWNER_ID
        from database import list_admins

        targets = [OWNER_ID]
        targets.extend(await list_admins())
        sent_any = False

        for admin_id in dict.fromkeys(targets):
            if not admin_id:
                continue
            try:
                await bot.send_message(admin_id, alert_text)
                sent_any = True
            except Exception:
                continue

        if sent_any:
            try:
                await message.answer("تم إرسال النداء إلى الأدمن.")
            except Exception:
                pass
        return

    # Ignore commands.
    if text.startswith("/"):
        return

    # Link removal.
    if ANTI_LINKS_ENABLED and is_link(text):
        await _punish_violation(message, "إرسال رابط")
        return

    # Long messages removal.
    if ANTI_LONG_MESSAGES_ENABLED and len(text) > MAX_MESSAGE_LENGTH:
        await _punish_violation(message, "إرسال رسالة طويلة")
        return

    # Simple anti-spam.
    if ANTI_SPAM_ENABLED:
        user_key = (message.chat.id, message.from_user.id)
        now = time()
        bucket = _message_times[user_key]
        bucket.append(now)

        while bucket and now - bucket[0] > SPAM_WINDOW_SECONDS:
            bucket.popleft()

        current_text = normalize_text(text)
        last_text = _last_text.get(user_key)
        last_text_at = _last_text_time.get(user_key, 0)

        repeated = last_text == current_text and (now - last_text_at) <= SPAM_WINDOW_SECONDS
        _last_text[user_key] = current_text
        _last_text_time[user_key] = now

        if len(bucket) > SPAM_MAX_MESSAGES or repeated:
            await _punish_violation(message, "السبام")
            return
