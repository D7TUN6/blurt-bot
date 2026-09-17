import asyncio
import logging
import os
import re
import signal
import sys
from pathlib import Path

import aiosqlite
from telegram import BotCommand, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

sys.path.insert(0, str(Path(__file__).parent.parent))

from src import db, i18n
from src.config import AppState
from src.middleware import check_access, is_chat_admin
from src.handlers import start, admin, access, security, social, clans, fun

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("blurt")


async def post_init(app: Application):
    state: AppState = app.bot_data["state"]
    state.app = app

    db_path = os.environ.get("DB_PATH", "blurt.db")
    state.db = await aiosqlite.connect(db_path)
    await db.init_schema(state.db)

    bot_info = await app.bot.get_me()
    state.bot_username = bot_info.username or ""
    logger.info(f"bot: @{state.bot_username} (id {bot_info.id})")

    model_dir = os.environ.get("SENSEVOICE_MODEL")
    if model_dir:
        try:
            from src.transcriber import Transcriber
            state.transcriber = Transcriber(model_dir)
            state.unload_task = asyncio.create_task(_idle_unloader(state.transcriber))
            logger.info("transcriber configured (lazy load)")
        except Exception as e:
            logger.warning(f"transcriber disabled: {e}")

    try:
        from src.filter import ContentFilter
        state.filter = ContentFilter()
        logger.info("content filter loaded")
    except Exception as e:
        logger.warning(f"content filter disabled: {e}")

    commands_ru = [BotCommand(c, d) for c, d in i18n.commands("ru")]
    commands_en = [BotCommand(c, d) for c, d in i18n.commands("en")]
    await app.bot.set_my_commands(commands_ru, language_code="ru")
    await app.bot.set_my_commands(commands_en, language_code="en")
    await app.bot.set_my_commands(commands_ru)
    logger.info("bot menu commands registered")


async def _idle_unloader(transcriber):
    from src.transcriber import UNLOAD_INTERVAL
    try:
        while True:
            await asyncio.sleep(UNLOAD_INTERVAL)
            transcriber.maybe_unload()
    except asyncio.CancelledError:
        return


async def post_shutdown(app: Application):
    state: AppState = app.bot_data.get("state")
    if state and state.unload_task:
        state.unload_task.cancel()
    if state and state.db:
        await state.db.close()


def make_command_handler(cmd_name: str):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        state: AppState = context.application.bot_data["state"]
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id if update.effective_user else 0
        text = (update.message.text or "").strip()

        normalized = text.lower()
        command_name = normalized.split()[0].lstrip('/').split('@')[0]

        access_check = await check_access(state, context.application, chat_id, user_id, command_name)
        if not access_check.allowed:
            lang = await db.get_lang(state.db, chat_id)
            await update.message.reply_text(i18n.t("error_no_permission", lang))
            return

        args = text[len(cmd_name) + 1:].strip() if text.startswith(f"/{cmd_name}") else ""
        if text.startswith(f"/{cmd_name}@"):
            args = text.split(None, 1)[1] if len(text.split(None, 1)) > 1 else ""

        dispatch = {
            "start": lambda: start.handle_start(update, context),
            "help": lambda: start.handle_help(update, context),
            "settings": lambda: start.handle_settings(update, context),
            "ban": lambda: admin.handle_ban(update, context, args),
            "kick": lambda: admin.handle_kick(update, context, args),
            "unmute": lambda: admin.handle_unmute(update, context),
            "warns": lambda: admin.handle_warns(update, context),
            "amnesty": lambda: admin.handle_amnesty(update, context),
            "modlog": lambda: admin.handle_modlog(update, context),
            "ranks": lambda: access.handle_ranks(update, context),
            "karma": lambda: social.handle_karma(update, context),
            "topkarma": lambda: social.handle_top_karma(update, context),
            "rel": lambda: social.handle_rel(update, context),
            "marry": lambda: social.handle_marry(update, context),
            "divorce": lambda: social.handle_divorce(update, context),
            "coins": lambda: social.handle_coins(update, context),
            "topcoins": lambda: social.handle_top_coins(update, context),
            "fox": lambda: fun.handle_fox(update, context),
            "cat": lambda: fun.handle_cat(update, context),
            "dog": lambda: fun.handle_dog(update, context),
            "ball": lambda: fun.handle_ball(update, context),
        }.get(cmd_name)

        if dispatch:
            await dispatch()
        else:
            await _dispatch_with_args(update, context, cmd_name, args)

    return handler


async def _dispatch_with_args(update: Update, context: ContextTypes.DEFAULT_TYPE, cmd_name: str, args: str):
    if cmd_name == "lang":
        await start.handle_lang_set(update, context, args)
    elif cmd_name == "mute":
        parts = args.split()
        duration = int(parts[0]) if parts and parts[0].isdigit() else 60
        reason = ' '.join(parts[1:]) if len(parts) > 1 else ""
        await admin.handle_mute(update, context, duration, reason)
    elif cmd_name == "warn":
        await admin.handle_warn(update, context, args)
    elif cmd_name == "unwarn":
        warn_id = int(args) if args.isdigit() else 0
        await admin.handle_unwarn(update, context, warn_id)
    elif cmd_name == "rank":
        await access.handle_rank(update, context, args)
    elif cmd_name == "dk":
        await access.handle_dk(update, context, args)
    elif cmd_name == "ldk":
        await access.handle_ldk(update, context, args)
    elif cmd_name == "antiraid":
        await security.handle_antiraid(update, context, args)
    elif cmd_name == "minreg":
        await security.handle_minreg(update, context, args)
    elif cmd_name == "filters":
        await security.handle_filters(update, context, args)
    elif cmd_name == "welcometext":
        await security.handle_welcome_text(update, context, args)
    elif cmd_name == "autokick":
        await security.handle_autokick(update, context, args)
    elif cmd_name == "rules":
        await security.handle_rules(update, context)
    elif cmd_name == "give":
        await social.handle_give(update, context, args)
    elif cmd_name == "clan":
        await clans.handle_clan(update, context, args)
    elif cmd_name in ("rep",):
        await fun.handle_rep(update, context, args)
    elif cmd_name in ("say", "tts"):
        from src.handlers.say import handle_say
        await handle_say(update, context, args)
    elif cmd_name == "calc":
        await fun.handle_calc(update, context, args)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    msg = update.message
    if not msg:
        return

    chat_id = msg.chat.id
    user_id = msg.from_user.id if msg.from_user else 0

    if msg.new_chat_members:
        await security.check_new_member(update, context)

    if state.transcriber and state.bot_username:
        if msg.reply_to_message:
            reply = msg.reply_to_message
            is_media = reply.voice or reply.video_note
            mention = f"@{state.bot_username.lower()}"
            pinged = (msg.text or "").lower().find(mention) >= 0
            if is_media and pinged:
                lang = await db.get_lang(state.db, chat_id)
                result = await _handle_voice_video(reply, state, lang)
                if result:
                    await msg.reply_text(result)
                    return

    if state.transcriber:
        lang = await db.get_lang(state.db, chat_id)
        result = await _handle_voice_video(msg, state, lang)
        if result:
            await msg.reply_text(result)
            return

    text = msg.text
    if not text:
        return

    await db.ensure_chat(state.db, chat_id)
    trimmed = text.strip()

    if not trimmed.startswith('/'):
        if chat_id in state.pending_rules:
            if await is_chat_admin(context.application, chat_id, user_id):
                lang = await db.get_lang(state.db, chat_id)
                await db.set_rules(state.db, chat_id, trimmed)
                state.pending_rules.discard(chat_id)
                await msg.reply_text(i18n.t("rules_saved", lang))
                return

        if await social.try_rp(update, context):
            return

        if await social.try_karma(update, context):
            return

    if not await security.check_filters(update, context):
        return

    lower = text.lower()
    first_word = lower.split()[0] if lower.split() else ""
    if '@' in first_word:
        cmd_part = first_word[:first_word.index('@')]
        rest = lower[len(first_word):]
        normalized = f"{cmd_part}{rest}"
    else:
        normalized = lower

    command_name = normalized.split()[0].lstrip('/')

    access_check = await check_access(state, context.application, chat_id, user_id, command_name)
    if not access_check.allowed:
        lang = await db.get_lang(state.db, chat_id)
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    cmd_map = {
        "/start": "start", "/help": "help", "/settings": "settings",
        "/ban": "ban", "/kick": "kick", "/unmute": "unmute",
        "/warns": "warns", "/amnesty": "amnesty", "/modlog": "modlog",
        "/ranks": "ranks", "/karma": "karma", "/topkarma": "topkarma",
        "/rel": "rel", "/marry": "marry", "/divorce": "divorce",
        "/coins": "coins", "/topcoins": "topcoins",
        "/fox": "fox", "/cat": "cat", "/dog": "dog", "/ball": "ball",
        "/rules": "rules",
    }

    for prefix in ["/lang ", "/mute", "/warn ", "/unwarn ", "/rank", "/dk", "/ldk",
                    "/antiraid", "/minreg", "/filters", "/welcometext ", "/autokick",
                    "/give ", "/clan", "/rep ", "/say ", "/tts ", "/calc "]:
        if normalized.startswith(prefix) or normalized == prefix.rstrip():
            cmd_name = prefix.strip().lstrip('/').rstrip(' ')
            args = normalized[len(prefix):].strip() if normalized.startswith(prefix) else ""
            await _dispatch_with_args(update, context, cmd_name, args)
            return

    if normalized in cmd_map:
        handler = make_command_handler(cmd_map[normalized].lstrip('/'))
        await handler(update, context)


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start.handle_callback(update, context)


async def _handle_voice_video(msg, state: AppState, lang: str) -> str:
    if not state.transcriber:
        return ""

    file_id = None
    ext = "ogg"

    if msg.voice:
        file_id = msg.voice.file_id
        ext = (msg.voice.mime_type or "audio/ogg").split("/")[-1]
    elif msg.video_note:
        file_id = msg.video_note.file_id
        ext = "mp4"
    else:
        return ""

    try:
        file = await state.app.bot.get_file(file_id)
        local_path = f"/tmp/blurt_voice_{msg.message_id}_{msg.chat.id}.{ext}"
        logger.info("downloading file %s to %s", file.file_path, local_path)
        await file.download_to_drive(local_path)
        logger.info("downloaded %s (%d bytes)", local_path, Path(local_path).stat().st_size)
    except Exception as e:
        logger.error("failed to get file: %s", e, exc_info=True)
        return i18n.t("voice_error_load", lang)

    try:
        result = await state.transcriber.transcribe(local_path)
    except Exception as e:
        logger.error("transcription failed: %s", e, exc_info=True)
        result = None
    finally:
        try:
            Path(local_path).unlink()
        except OSError:
            pass

    if result:
        punctuated = state.transcriber.enhance_punctuation(result)
        return i18n.t_fmt("voice_prefix", lang, {"text": punctuated or result})
    return ""


def main():
    db_path = os.environ.get("DB_PATH", "blurt.db")
    state = AppState(db=None, bot_username="")

    bot_api_url = os.environ.get("BOT_API_URL", "").strip()

    builder = Application.builder()
    builder.token(os.environ["BOT_TOKEN"])

    if bot_api_url:
        logger.info("using local bot api server: %s", bot_api_url)
        builder.base_url(bot_api_url + "/bot")

    builder.post_init(post_init)
    builder.post_shutdown(post_shutdown)

    app = builder.build()
    app.bot_data["state"] = state

    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_message))

    for cmd in ["start", "help", "settings", "ban", "kick", "unmute",
                "warns", "amnesty", "modlog", "ranks", "karma", "topkarma",
                "rel", "marry", "divorce", "coins", "topcoins",
                "fox", "cat", "dog", "ball", "rules"]:
        app.add_handler(CommandHandler(cmd, make_command_handler(cmd)))

    for cmd in ["lang", "mute", "warn", "unwarn", "rank", "dk", "ldk",
                "antiraid", "minreg", "filters", "welcometext", "autokick",
                "give", "clan", "rep", "say", "tts", "calc"]:
        app.add_handler(CommandHandler(cmd, make_command_handler(cmd)))

    logger.info("starting polling")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
