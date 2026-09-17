import asyncio
from typing import TYPE_CHECKING, Optional

import aiosqlite
from telegram.ext import Application

if TYPE_CHECKING:
    from .filter import ContentFilter
    from .transcriber import Transcriber


class AppState:
    def __init__(self, db: aiosqlite.Connection, bot_username: str = ""):
        self.db = db
        self.bot_username = bot_username
        self.rank_cache: dict[tuple[int, int], int] = {}
        self.dk_cache: dict[tuple[int, str], int] = {}
        self.ldk_cache: dict[tuple[int, int, str], bool] = {}
        self.transcriber: Optional["Transcriber"] = None
        self.filter: Optional["ContentFilter"] = None
        self.pending_rules: set[int] = set()
        self.app: Optional[Application] = None
        self.unload_task: Optional["asyncio.Task"] = None

    def invalidate_rank(self, chat_id: int, user_id: int):
        self.rank_cache.pop((chat_id, user_id), None)

    def invalidate_dk(self, chat_id: int, command: str):
        self.dk_cache.pop((chat_id, command), None)

    def invalidate_ldk(self, chat_id: int, user_id: int):
        keys = [k for k in self.ldk_cache if k[0] == chat_id and k[1] == user_id]
        for k in keys:
            del self.ldk_cache[k]
