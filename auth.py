from __future__ import annotations

from config import OWNER_ID
from database import is_admin


def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID


async def is_staff(user_id: int) -> bool:
    if is_owner(user_id):
        return True
    return await is_admin(user_id)
