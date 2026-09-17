import io
import logging

from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState
from tts.config import TTSConfig
from tts.parser import parse_say_args
from tts.engines import get_engine, list_engines
from tts.converter import wav_to_ogg

logger = logging.getLogger(__name__)


async def handle_say(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if not raw_args:
        help_text = (
            "Usage:\n"
            "/say [flags] <text>\n"
            "/say <engine>:<mode>:<voice>:<pitch>:<speed> <text>\n\n"
            f"Engines: {', '.join(list_engines())}\n"
            "Example: /say -e pico -v de-DE halo welt"
        )
        await msg.reply_text(help_text)
        return

    cfg, text = parse_say_args(raw_args)
    if not text:
        await msg.reply_text(i18n.t("error_say_empty", lang))
        return

    engine = get_engine(cfg.engine)
    try:
        wav_bytes = await engine.generate(
            text=text,
            voice=cfg.engine_voice(engine.default_voice),
            pitch=cfg.pitch,
            speed=cfg.speed,
            mode=cfg.mode,
        )
        ogg_bytes = await wav_to_ogg(wav_bytes)
        await msg.reply_voice(voice=io.BytesIO(ogg_bytes))
    except Exception as e:
        logger.error("tts failed: %s", e, exc_info=True)
        await msg.reply_text(i18n.t("error_tts", lang))
