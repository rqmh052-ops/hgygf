from __future__ import annotations

import html
import re
from datetime import timedelta
from typing import Optional


LINK_RE = re.compile(
    r"(?i)\b((?:https?://|www\.)\S+|(?:t\.me/|telegram\.me/)\S+)"
)


def escape_html(text: str) -> str:
    return html.escape(text, quote=False)


def extract_message_text(message) -> str:
    text = message.text or message.caption or ""
    return text.strip()


def is_link(text: str) -> bool:
    return bool(LINK_RE.search(text))


def normalize_text(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def parse_duration(value: str) -> Optional[int]:
    """
    Accepts values like: 30s, 10m, 6h, 2d.
    If only a number is given, it is treated as minutes.
    Returns seconds.
    """
    if not value:
        return None

    value = value.strip().lower()
    match = re.fullmatch(r"(\d+)([smhd]?)", value)
    if not match:
        return None

    amount = int(match.group(1))
    unit = match.group(2) or "m"

    if unit == "s":
        return amount
    if unit == "m":
        return amount * 60
    if unit == "h":
        return amount * 3600
    if unit == "d":
        return amount * 86400
    return None


def format_seconds(seconds: int) -> str:
    if seconds % 86400 == 0:
        return f"{seconds // 86400} يوم"
    if seconds % 3600 == 0:
        return f"{seconds // 3600} ساعة"
    if seconds % 60 == 0:
        return f"{seconds // 60} دقيقة"
    return f"{seconds} ثانية"


def get_reply_target_user(message):
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user
    return None


def build_message_link(chat_id: int, message_id: int) -> str | None:
    chat_str = str(chat_id)
    if chat_str.startswith("-100"):
        internal_id = chat_str[4:]
        return f"https://t.me/c/{internal_id}/{message_id}"
    return None


def clamp_text(text: str, limit: int = 3500) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."
