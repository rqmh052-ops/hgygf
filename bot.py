from __future__ import annotations

import asyncio
import contextlib
import sys

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN
from database import init_db
from moderation import router as moderation_router
from protection import router as protection_router
from scheduler import router as scheduler_router, start_scheduler
from warns import router as warns_router


async def main() -> None:
    if not BOT_TOKEN:
        print("BOT_TOKEN is missing. Put it in .env and run again.", file=sys.stderr)
        return

    await init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher()
    dp.include_router(moderation_router)
    dp.include_router(warns_router)
    dp.include_router(scheduler_router)
    dp.include_router(protection_router)

    scheduler_task = start_scheduler(bot)

    try:
        await dp.start_polling(bot)
    finally:
        scheduler_task.cancel()
        with contextlib.suppress(Exception):
            await scheduler_task
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
