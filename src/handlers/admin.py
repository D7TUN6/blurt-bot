import logging

from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState
from ..middleware import is_chat_admin


async def handle_ban(update: Update, context: ContextTypes.DEFAULT_TYPE, reason: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if update.effective_chat.type == "private":
        await msg.reply_text(i18n.t("error_not_group", lang))
        return

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    if target.id == user_id:
        await msg.reply_text(i18n.t("error_self_action", lang))
        return

    me = await context.bot.get_me()
    if target.id == me.id:
        await msg.reply_text(i18n.t("error_bot_action", lang))
        return

    if await is_chat_admin(context.application, chat_id, target.id):
        await msg.reply_text(i18n.t("error_target_admin", lang))
        return

    target_name = target.username or ""
    admin_name = msg.from_user.username if msg.from_user else ""
    reason_str = reason if reason else i18n.t("reason_unset", lang)

    try:
        await context.bot.ban_chat_member(chat_id, target.id)
        await db.log_mod_action(state.db, chat_id, "ban", target.id, target_name, user_id, admin_name, reason_str)
        text = i18n.t_fmt("ban_done", lang, {"user": f"@{target_name}", "reason": reason_str})
        await msg.reply_text(text)
    except Exception as e:
        logging.error(f"ban failed: {e}")


async def handle_kick(update: Update, context: ContextTypes.DEFAULT_TYPE, reason: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if update.effective_chat.type == "private":
        await msg.reply_text(i18n.t("error_not_group", lang))
        return

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    if target.id == user_id:
        await msg.reply_text(i18n.t("error_self_action", lang))
        return

    me = await context.bot.get_me()
    if target.id == me.id:
        await msg.reply_text(i18n.t("error_bot_action", lang))
        return

    target_name = target.username or ""
    admin_name = msg.from_user.username if msg.from_user else ""
    reason_str = reason if reason else i18n.t("reason_unset", lang)

    try:
        await context.bot.ban_chat_member(chat_id, target.id)
        await context.bot.unban_chat_member(chat_id, target.id)
        await db.log_mod_action(state.db, chat_id, "kick", target.id, target_name, user_id, admin_name, reason_str)
        text = i18n.t_fmt("kick_done", lang, {"user": f"@{target_name}", "reason": reason_str})
        await msg.reply_text(text)
    except Exception as e:
        logging.error(f"kick failed: {e}")


async def handle_mute(update: Update, context: ContextTypes.DEFAULT_TYPE, duration_min: int, reason: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if update.effective_chat.type == "private":
        await msg.reply_text(i18n.t("error_not_group", lang))
        return

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    target_name = target.username or ""
    admin_name = msg.from_user.username if msg.from_user else ""
    reason_str = reason if reason else i18n.t("reason_unset", lang)

    from datetime import datetime, timedelta
    until_date = None
    if duration_min > 0:
        until_date = datetime.now() + timedelta(minutes=duration_min)

    from telegram import ChatPermissions
    permissions = ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
        can_invite_users=False,
        can_change_info=False,
        can_pin_messages=False,
        can_manage_topics=False,
    )

    try:
        if until_date:
            await context.bot.restrict_chat_member(chat_id, target.id, permissions, until_date=until_date)
        else:
            await context.bot.restrict_chat_member(chat_id, target.id, permissions)

        expires = until_date.strftime("%Y-%m-%d %H:%M:%S") if until_date else None
        await db.add_mute(state.db, chat_id, target.id, user_id, reason_str, expires)
        await db.log_mod_action(state.db, chat_id, "mute", target.id, target_name, user_id, admin_name, reason_str, duration_min)
        text = i18n.t_fmt("mute_done", lang, {"user": f"@{target_name}", "duration": str(duration_min), "reason": reason_str})
        await msg.reply_text(text)
    except Exception as e:
        logging.error(f"mute failed: {e}")


async def handle_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    await db.remove_mute(state.db, chat_id, target.id)

    from telegram import ChatPermissions
    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_invite_users=True,
        can_change_info=True,
        can_pin_messages=True,
        can_manage_topics=True,
    )

    try:
        await context.bot.restrict_chat_member(chat_id, target.id, permissions)
        target_name = target.username or ""
        admin_name = msg.from_user.username if msg.from_user else ""
        await db.log_mod_action(state.db, chat_id, "unmute", target.id, target_name, user_id, admin_name)
        await msg.reply_text(i18n.t("unmute_done", lang))
    except Exception as e:
        logging.error(f"unmute failed: {e}")


async def handle_warn(update: Update, context: ContextTypes.DEFAULT_TYPE, reason: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    settings = await db.get_settings(state.db, chat_id)
    reason_str = reason if reason else None
    warn_id = await db.add_warn(state.db, chat_id, target.id, user_id, reason_str, settings.warn_period_days)

    target_name = target.username or ""
    admin_name = msg.from_user.username if msg.from_user else ""
    await db.log_mod_action(state.db, chat_id, "warn", target.id, target_name, user_id, admin_name, reason)

    reason_display = reason if reason else i18n.t("reason_none", lang)
    text = i18n.t_fmt("warn_done", lang, {"id": str(warn_id), "user": f"@{target_name}", "reason": reason_display})
    await msg.reply_text(text)

    warn_count = await db.count_active_warns(state.db, chat_id, target.id)
    if warn_count >= settings.warn_limit:
        action_text = i18n.t_fmt("warn_limit_reached", lang, {
            "limit": str(settings.warn_limit),
            "action": settings.warn_action,
        })
        await msg.reply_text(action_text)

        if settings.warn_action == "ban":
            await context.bot.ban_chat_member(chat_id, target.id)
            await db.log_mod_action(state.db, chat_id, "auto_ban", target.id, target_name, 0, "system", "warn_limit")
        elif settings.warn_action == "kick":
            await context.bot.ban_chat_member(chat_id, target.id)
            await context.bot.unban_chat_member(chat_id, target.id)
            await db.log_mod_action(state.db, chat_id, "auto_kick", target.id, target_name, 0, "system", "warn_limit")


async def handle_warns(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    target = None
    if msg.reply_to_message and msg.reply_to_message.from_user:
        target = msg.reply_to_message.from_user
    elif msg.from_user:
        target = msg.from_user

    if not target:
        return

    warns = await db.get_active_warns(state.db, chat_id, target.id)
    target_name = target.username or ""

    if not warns:
        text = i18n.t_fmt("warns_empty", lang, {"user": f"@{target_name}"})
    else:
        none_reason = i18n.t("warn_reason_empty", lang)
        lines = [f"#{w.id} - {w.reason or none_reason} ({w.created_at})" for w in warns]
        text = i18n.t_fmt("warns_list", lang, {"user": f"@{target_name}", "list": "\n".join(lines)})

    await msg.reply_text(text)


async def handle_unwarn(update: Update, context: ContextTypes.DEFAULT_TYPE, warn_id: int):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    if await db.remove_warn(state.db, warn_id):
        text = i18n.t_fmt("warn_removed", lang, {"id": str(warn_id)})
    else:
        text = i18n.t("unwarn_not_found", lang)

    await msg.reply_text(text)


async def handle_amnesty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    user_id = msg.from_user.id if msg.from_user else 0
    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        await msg.reply_text(i18n.t("error_reply_target", lang))
        return

    count = await db.remove_warns_for_user(state.db, chat_id, target.id)
    target_name = target.username or ""
    text = i18n.t_fmt("amnesty_done", lang, {"count": str(count), "user": f"@{target_name}"})
    await msg.reply_text(text)


async def handle_modlog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    entries = await db.get_mod_log(state.db, chat_id, 10)

    if not entries:
        await msg.reply_text(i18n.t("modlog_empty", lang))
    else:
        lines = [i18n.t_fmt("modlog_entry", lang, {
            "date": e.created_at,
            "action": e.action,
            "target": e.target_name,
            "reason": e.reason or "—",
        }) for e in entries]
        await msg.reply_text("\n".join(lines))
