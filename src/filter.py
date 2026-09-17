import os
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

import aiohttp
from telegram import Message

if TYPE_CHECKING:
    from .config import AppState


@dataclass
class FilterResult:
    action: str
    reason: str
    duration_secs: Optional[int] = None


def normalize_text(text: str) -> str:
    result = []
    for ch in text:
        cp = ord(ch)
        if cp in (0x200B, 0x200C, 0x200D, 0xFEFF, 0x00AD):
            continue
        if 0x0300 <= cp <= 0x036F or 0x1AB0 <= cp <= 0x1AFF or 0x1DC0 <= cp <= 0x1DFF or 0x20D0 <= cp <= 0x20FF or 0xFE20 <= cp <= 0xFE2F:
            continue

        cyrillic_map = {
            'а': 'a', 'А': 'a', 'я': 'a', 'Я': 'a',
            'б': 'b', 'Б': 'b',
            'в': 'v', 'В': 'v',
            'г': 'g', 'Г': 'g',
            'д': 'd', 'Д': 'd',
            'е': 'e', 'Е': 'e', 'э': 'e', 'Э': 'e', 'ё': 'e', 'Ё': 'e',
            'ж': 'zh', 'Ж': 'zh',
            'з': 'z', 'З': 'z',
            'и': 'i', 'И': 'i', 'ы': 'i', 'Ы': 'i',
            'й': 'y', 'Й': 'y',
            'к': 'k', 'К': 'k',
            'л': 'l', 'Л': 'l',
            'м': 'm', 'М': 'm',
            'н': 'n', 'Н': 'n',
            'о': 'o', 'О': 'o',
            'п': 'p', 'П': 'p',
            'р': 'r', 'Р': 'r',
            'с': 's', 'С': 's',
            'т': 't', 'Т': 't',
            'у': 'u', 'У': 'u', 'ю': 'u', 'Ю': 'u',
            'ф': 'f', 'Ф': 'f',
            'х': 'h', 'Х': 'h',
            'ц': 'c', 'Ц': 'c',
            'ч': 'ch', 'Ч': 'ch',
            'ш': 'sh', 'Ш': 'sh',
            'щ': 'sch', 'Щ': 'sch',
            'ь': '', 'Ь': '', 'ъ': '', 'Ъ': '',
        }
        if ch in cyrillic_map:
            result.append(cyrillic_map[ch])
            continue

        small_caps_map = {
            'ᴀ': 'a', 'ʙ': 'b', 'ᴄ': 'c', 'ᴅ': 'd', 'ᴇ': 'e',
            'ꜰ': 'f', 'ɢ': 'g', 'ʜ': 'h', 'ɪ': 'i', 'ᴊ': 'j',
            'ᴋ': 'k', 'ʟ': 'l', 'ᴍ': 'm', 'ɴ': 'n', 'ᴏ': 'o',
            'ᴘ': 'p', 'ǫ': 'q', 'ʀ': 'r', 'ꜱ': 's', 'ᴛ': 't',
            'ᴜ': 'u', 'ᴠ': 'v', 'ᴡ': 'w', 'ʏ': 'y', 'ᴢ': 'z',
        }
        if ch in small_caps_map:
            result.append(small_caps_map[ch])
            continue

        if ch.isascii() and (ch.isalnum() or ch == ' '):
            result.append(ch.lower())

    return ''.join(result)


class ContentFilter:
    def __init__(self):
        self.invite_link_re = re.compile(
            r'(?i)(t\.me/joinchat/|t\.me/\+|telegram\.me/joinchat/|telegram\.me/\+)'
        )
        self.ad_referral_re = re.compile(
            r'(?i)(подписывай|реклам|заработ|деньги|бесплатно|free money|giveaway|referral|реферал|bot link|реклама канала)'
        )
        self.beggar_re = re.compile(
            r'(?i)(скинь|донат|помоги деньгами|переведи|donat|кинь денег|на карту)'
        )

        self.slurs = ["нигер", "ниггер", "хач", "чурк", "жид"]
        self.contextual_slurs = ["пидор", "педик", "пидр"]
        self.political_markers = ["освобождение украины", "зеленский", "zelensky"]
        self.nazi_symbols = ["卐", "卍", "☼", "᛭"]
        self.evasion_patterns = [
            re.compile(r'(?i)(n[\s._\-]*a[\s._\-]*z[\s._\-]*[i1!][\s._\-]*s[\s._\-]*t)'),
            re.compile(r'(?i)(n[\s._\-]*[a4@][\s._\-]*c[\s._\-]*[i1!]+[\s._\-]*[s3][s3]k)'),
        ]

        self.normalized_slurs = [normalize_text(s) for s in self.slurs]
        self.normalized_contextual = [normalize_text(s) for s in self.contextual_slurs]
        self.normalized_political = [normalize_text(s) for s in self.political_markers]

        self.rate_limiters: dict[tuple[int, int], list[float]] = defaultdict(list)

        self.ollama_url = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        self.ollama_model = os.environ.get("OLLAMA_MODEL", "mistral:7b-instruct")

    def layer0_rate_limit(self, chat_id: int, user_id: int) -> Optional[FilterResult]:
        now = time.monotonic()
        key = (chat_id, user_id)
        timestamps = self.rate_limiters[key]
        timestamps[:] = [t for t in timestamps if now - t < 3]

        if len(timestamps) >= 5:
            timestamps.clear()
            return FilterResult(action="mute", reason="spam_rate_limit", duration_secs=3 * 3600)

        timestamps.append(now)
        return None

    def layer0_links_and_ads(self, text: str) -> Optional[FilterResult]:
        if self.invite_link_re.search(text):
            return FilterResult(action="ban", reason="invite_link")
        if self.ad_referral_re.search(text) and self.invite_link_re.search(text):
            return FilterResult(action="ban", reason="ad_with_link")
        if self.beggar_re.search(text):
            return FilterResult(action="warn", reason="begging", duration_secs=5 * 3600)
        return None

    def layer1_check(self, text: str) -> Optional[FilterResult]:
        normalized = normalize_text(text)

        for pattern in self.evasion_patterns:
            if pattern.search(normalized):
                return FilterResult(action="ban", reason="nazi_evasion")

        for symbol in self.nazi_symbols:
            if symbol in text:
                return FilterResult(action="ban", reason="nazi_symbol")

        for i, marker in enumerate(self.political_markers):
            if self.normalized_political[i] in normalized or marker.lower() in text.lower():
                return FilterResult(action="mute", reason="political_content", duration_secs=24 * 3600)

        for i, slur in enumerate(self.slurs):
            pattern = re.compile(r'(?<![а-яёa-z])' + re.escape(slur) + r'(?![а-яёa-z])', re.IGNORECASE)
            if pattern.search(text) or self.normalized_slurs[i] in normalized:
                return FilterResult(action="ban", reason="slur_detected")

        lower = text.lower()
        for i, slur in enumerate(self.contextual_slurs):
            if slur in lower or self.normalized_contextual[i] in normalized:
                words = lower.split()
                slur_pos = None
                for j, w in enumerate(words):
                    if slur in w:
                        slur_pos = j
                        break
                if slur_pos is not None:
                    is_self = (slur_pos > 0 and words[slur_pos - 1] in ("я", "я,")) or \
                              (len(words) >= 2 and words[0] == "я" and slur_pos == 1)
                    if is_self:
                        return None
                return FilterResult(action="ban", reason="slur_directed")

        return None

    async def layer2_check(self, text: str) -> Optional[FilterResult]:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                prompt = (
                    "You are a content moderation classifier for a Telegram chat. Analyze the message.\n\n"
                    "RULES (flag true ONLY for clear violations):\n"
                    "- Direct calls for violence or harm against specific people = true\n"
                    "- Explicit slurs targeting a person or group = true\n"
                    "- Nazi/fascist propaganda or symbols = true\n"
                    "- Spam or scam messages = true\n\n"
                    "DO NOT FLAG (respond false):\n"
                    "- Casual conversation, even if edgy\n"
                    "- Self-deprecation or jokes among friends\n"
                    "- Historical statements or references\n"
                    "- Metaphors, euphemisms, or innocent words that look suspicious\n"
                    "- Medical/health discussion\n"
                    "- Political opinions (not incitement)\n"
                    "- Sarcasm or irony without real harmful intent\n\n"
                    f'Message: "{text}"\n\n'
                    'Respond ONLY with JSON: {"flag": true} or {"flag": false}'
                )
                payload = {
                    "model": self.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.1, "num_predict": 20},
                }
                async with session.post(f"{self.ollama_url}/api/generate", json=payload) as resp:
                    if resp.status != 200:
                        return None
                    body = await resp.json()
                    response_text = body.get("response", "")
                    if "true" not in response_text.lower():
                        return None

                    lower = text.lower()
                    is_political = any(w in lower for w in [
                        "политик", "выбор", "партия", "президент",
                        "война", "мир", "путин", "зеленск",
                    ])
                    if is_political:
                        return FilterResult(action="mute", reason="llm_political", duration_secs=24 * 3600)
                    return FilterResult(action="warn", reason="llm_hate_speech", duration_secs=6 * 3600)
        except Exception:
            return None

    async def check(self, msg: Message, app: Application, state: AppState) -> Optional[FilterResult]:
        chat_id = msg.chat.id
        user_id = msg.from_user.id if msg.from_user else 0

        if await is_chat_admin_fast(app, chat_id, user_id):
            return None

        text = msg.text or ""

        result = self.layer0_rate_limit(chat_id, user_id)
        if result:
            return result

        if text:
            result = self.layer0_links_and_ads(text)
            if result:
                return result

            result = self.layer1_check(text)
            if result:
                return result

            result = await self.layer2_check(text)
            if result:
                return result

        return None


async def is_chat_admin_fast(app: Application, chat_id: int, user_id: int) -> bool:
    try:
        member = await app.bot.get_chat_member(chat_id, user_id)
        from telegram import ChatMemberAdministrator, ChatMemberOwner
        return isinstance(member, (ChatMemberAdministrator, ChatMemberOwner))
    except Exception:
        return False
