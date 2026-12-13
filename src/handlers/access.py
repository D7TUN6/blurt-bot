from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState
from ..middleware import is_chat_admin, get_rank_cached


async def handle_rank(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    parts = args.split()

    if not parts:
        current = await get_rank_cached(state, chat_id, user_id)
        username = msg.from_user.username if msg.from_user else ""
        text = i18n.t_fmt("rank_current", lang, {"user": f"@{username}", "rank": str(current)})
        await msg.reply_text(text)
        return

    if msg.reply_to_message and msg.reply_to_message.from_user:
        target_id = msg.reply_to_message.from_user.id
        target_name = msg.reply_to_message.from_user.username or ""
    else:
        target_id = user_id
        target_name = (msg.from_user.username if msg.from_user else "") or i18n.t("unknown_user", lang)

    rank_str = parts[-1] if parts else "0"
    try:
        rank = int(rank_str)
        if not (0 <= rank <= 10):
            raise ValueError
    except ValueError:
        await msg.reply_text(i18n.t("rank_invalid", lang))
        return

    await db.set_rank(state.db, chat_id, target_id, rank)
    state.invalidate_rank(chat_id, target_id)

    text = i18n.t_fmt("rank_set", lang, {"user": f"@{target_name}", "rank": str(rank)})
    await msg.reply_text(text)


async def handle_ranks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    await update.message.reply_text(i18n.t("ranks_list", lang))


async def handle_dk(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    parts = args.split()
    if len(parts) < 2:
        command = parts[0] if parts else "help"
        current = await db.get_min_rank_for_command(state.db, chat_id, command)
        text = i18n.t_fmt("dk_current", lang, {"command": command, "rank": str(current)})
        await msg.reply_text(text)
        return

    command = parts[0].lstrip('/')
    try:
        rank = int(parts[1])
        if not (0 <= rank <= 10):
            raise ValueError
    except ValueError:
        await msg.reply_text(i18n.t("rank_invalid", lang))
        return

    await db.set_command_access(state.db, chat_id, command, rank)
    state.invalidate_dk(chat_id, command)

    text = i18n.t_fmt("dk_set", lang, {"command": command, "rank": str(rank)})
    await msg.reply_text(text)


async def handle_ldk(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    parts = args.split()
    if not parts:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    command = parts[0].lstrip('/')
    target_name = target.username or ""

    if len(parts) >= 2 and parts[1] == "-":
        await db.remove_personal_access(state.db, chat_id, target.id, command)
        state.invalidate_ldk(chat_id, target.id)
        text = i18n.t_fmt("ldk_removed", lang, {"user": f"@{target_name}", "command": command})
    else:
        await db.set_personal_access(state.db, chat_id, target.id, command, True)
        state.invalidate_ldk(chat_id, target.id)
        status = i18n.t("status_enabled", lang)
        text = i18n.t_fmt("ldk_set", lang, {"user": f"@{target_name}", "command": command, "status": status})

    await msg.reply_text(text)
