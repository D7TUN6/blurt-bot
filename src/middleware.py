from telegram import ChatMemberAdministrator, ChatMemberOwner
from telegram.ext import Application

from . import db
from .config import AppState
from .models import AccessCheck


async def is_chat_admin(app: Application, chat_id: int, user_id: int) -> bool:
    try:
        member = await app.bot.get_chat_member(chat_id, user_id)
        return isinstance(member, (ChatMemberAdministrator, ChatMemberOwner))
    except Exception:
        return False


async def get_rank_cached(state: AppState, chat_id: int, user_id: int) -> int:
    key = (chat_id, user_id)
    if key in state.rank_cache:
        return state.rank_cache[key]
    rank = await db.get_rank(state.db, chat_id, user_id)
    state.rank_cache[key] = rank
    return rank


async def get_dk_cached(state: AppState, chat_id: int, command: str) -> int:
    key = (chat_id, command)
    if key in state.dk_cache:
        return state.dk_cache[key]
    rank = await db.get_min_rank_for_command(state.db, chat_id, command)
    state.dk_cache[key] = rank
    return rank


async def check_access(
    state: AppState, app: Application, chat_id: int, user_id: int, command: str,
) -> AccessCheck:
    is_admin = await is_chat_admin(app, chat_id, user_id)
    if is_admin:
        return AccessCheck(allowed=True)

    user_rank = await get_rank_cached(state, chat_id, user_id)

    ldk_key = (chat_id, user_id, command)
    if ldk_key in state.ldk_cache:
        allowed = state.ldk_cache[ldk_key]
        return AccessCheck(allowed=allowed, reason=None if allowed else "ldk_denied")

    personal = await db.get_personal_access(state.db, chat_id, user_id, command)
    if personal is not None:
        state.ldk_cache[ldk_key] = personal
        return AccessCheck(allowed=personal, reason=None if personal else "ldk_denied")

    min_rank = await get_dk_cached(state, chat_id, command)
    if user_rank >= min_rank:
        return AccessCheck(allowed=True)
    return AccessCheck(allowed=False, reason=f"rank_required_{min_rank}")
