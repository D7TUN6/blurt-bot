from telegram import Update, ChatPermissions
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState
from ..middleware import is_chat_admin
from ..handlers.start import rules_keyboard


async def handle_antiraid(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    parts = args.split()

    if parts and parts[0] == "on":
        await db.update_setting_int(state.db, chat_id, "antiraid_enabled", 1)
        await msg.reply_text(i18n.t("antiraid_on", lang))
    elif parts and parts[0] == "off":
        await db.update_setting_int(state.db, chat_id, "antiraid_enabled", 0)
        await msg.reply_text(i18n.t("antiraid_off", lang))
    elif parts and parts[0] == "limit":
        limit = int(parts[1]) if len(parts) > 1 else 5
        window = int(parts[2]) if len(parts) > 2 else 60
        await db.update_setting_int(state.db, chat_id, "antiraid_limit", limit)
        await db.update_setting_int(state.db, chat_id, "antiraid_window", window)
        text = i18n.t_fmt("antiraid_limit_set", lang, {"limit": str(limit), "window": str(window)})
        await msg.reply_text(text)
    else:
        settings = await db.get_settings(state.db, chat_id)
        status = i18n.t("toggle_on", lang) if settings.antiraid_enabled else i18n.t("toggle_off", lang)
        text = i18n.t_fmt("antiraid_status", lang, {
            "status": status,
            "limit": str(settings.antiraid_limit),
            "window": str(settings.antiraid_window),
        })
        await msg.reply_text(text)


async def handle_minreg(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    days = int(args.strip()) if args.strip().isdigit() else 0
    await db.update_setting_int(state.db, chat_id, "min_reg_days", days)
    text = i18n.t_fmt("minreg_set", lang, {"days": str(days)})
    await msg.reply_text(text)


async def handle_filters(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    arg = args.strip()
    if arg == "on":
        await db.update_setting_int(state.db, chat_id, "filters_links", 1)
        await db.update_setting_int(state.db, chat_id, "filters_invites", 1)
        await msg.reply_text(i18n.t("filters_on", lang))
    elif arg == "off":
        await db.update_setting_int(state.db, chat_id, "filters_links", 0)
        await db.update_setting_int(state.db, chat_id, "filters_invites", 0)
        await msg.reply_text(i18n.t("filters_off", lang))
    else:
        settings = await db.get_settings(state.db, chat_id)
        links = i18n.t("toggle_on", lang) if settings.filters_links else i18n.t("toggle_off", lang)
        invites = i18n.t("toggle_on", lang) if settings.filters_invites else i18n.t("toggle_off", lang)
        text = i18n.t_fmt("filters_status", lang, {"links": links, "invites": invites})
        await msg.reply_text(text)


async def handle_welcome_text(update: Update, context: ContextTypes.DEFAULT_TYPE, text_arg: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    await db.update_setting(state.db, chat_id, "welcome_text", text_arg)
    await msg.reply_text(i18n.t("settings_welcome_set", lang))


async def handle_autokick(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0

    if not await is_chat_admin(context.application, chat_id, user_id):
        await msg.reply_text(i18n.t("error_no_permission", lang))
        return

    days = int(args.strip()) if args.strip().isdigit() else 0
    await db.update_setting_int(state.db, chat_id, "autokick_days", days)
    text = i18n.t_fmt("settings_autokick_set", lang, {"days": str(days)})
    await msg.reply_text(text)


async def check_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    settings = await db.get_settings(state.db, chat_id)

    if not settings.welcome_enabled:
        return

    if not update.message or not update.message.new_chat_members:
        return

    lang = await db.get_lang(state.db, chat_id)

    for member in update.message.new_chat_members:
        if member.is_bot:
            if settings.filters_bots:
                await context.bot.ban_chat_member(chat_id, member.id)
            continue

        if settings.min_reg_days > 0:
            cursor = await state.db.execute(
                "SELECT COUNT(*) FROM antiraid_log WHERE chat_id = ? AND user_id = ?",
                (chat_id, member.id),
            )
            row = await cursor.fetchone()
            is_new = row[0] if row else 0
            if is_new == 0:
                await db.check_antiraid(state.db, chat_id, member.id, 1, settings.min_reg_days * 86400)

        if settings.antiraid_enabled:
            triggered = await db.check_antiraid(
                state.db, chat_id, member.id, settings.antiraid_limit, settings.antiraid_window
            )
            if triggered:
                await context.bot.ban_chat_member(chat_id, member.id)
                text = i18n.t_fmt("antiraid_triggered", lang, {"count": "1"})
                await update.message.reply_text(text)
                continue

        name = member.first_name or ""
        default_welcome = i18n.t_fmt("welcome_member", lang, {"name": name})
        welcome = (settings.welcome_text or default_welcome).replace("{имя}", name).replace("{name}", name)
        await update.message.reply_text(welcome)


async def check_filters(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    state: AppState = context.application.bot_data["state"]

    if not state.filter or not update.message:
        return True

    chat_id = update.effective_chat.id
    settings = await db.get_settings(state.db, chat_id)
    links = bool(settings.filters_links)
    invites = bool(settings.filters_invites)
    if not links and not invites:
        return True

    result = await state.filter.check(
        update.message, context.application, state, links=links, invites=invites
    )
    if not result:
        return True

    lang = await db.get_lang(state.db, chat_id)
    reason = i18n.t(f"filter_reason_{result.reason}", lang)

    await update.message.delete()

    if result.action == "allow":
        return True
    elif result.action == "delete":
        text = i18n.t_fmt("filter_deleted", lang, {"reason": reason})
        await context.bot.send_message(chat_id, text)
        return False
    elif result.action == "mute":
        duration = result.duration_secs or 3600
        user_id = update.message.from_user.id if update.message.from_user else 0
        from datetime import datetime, timedelta
        until = datetime.utcnow() + timedelta(seconds=duration)
        permissions = ChatPermissions(can_send_messages=False)
        await context.bot.restrict_chat_member(chat_id, user_id, permissions, until_date=until)
        hours = duration // 3600
        minutes = (duration % 3600) // 60
        dur_str = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m"
        text = i18n.t_fmt("filter_muted", lang, {"dur": dur_str, "reason": reason})
        await context.bot.send_message(chat_id, text)
        return False
    elif result.action == "ban":
        user_id = update.message.from_user.id if update.message.from_user else 0
        await context.bot.ban_chat_member(chat_id, user_id)
        text = i18n.t_fmt("filter_banned", lang, {"reason": reason})
        await context.bot.send_message(chat_id, text)
        return False
    elif result.action == "warn":
        user_id = update.message.from_user.id if update.message.from_user else 0
        settings = await db.get_settings(state.db, chat_id)
        await db.add_warn(state.db, chat_id, user_id, 0, result.reason, settings.warn_period_days)
        warns = await db.count_active_warns(state.db, chat_id, user_id)

        if result.duration_secs:
            from datetime import datetime, timedelta
            until = datetime.utcnow() + timedelta(seconds=result.duration_secs)
            permissions = ChatPermissions(can_send_messages=False)
            await context.bot.restrict_chat_member(chat_id, user_id, permissions, until_date=until)
            hours = result.duration_secs // 3600
            text = i18n.t_fmt("filter_warn_muted", lang, {
                "warns": str(warns), "limit": str(settings.warn_limit),
                "hours": str(hours), "reason": reason,
            })
        else:
            text = i18n.t_fmt("filter_warn", lang, {
                "warns": str(warns), "limit": str(settings.warn_limit), "reason": reason,
            })

        await context.bot.send_message(chat_id, text)

        if warns >= settings.warn_limit:
            await context.bot.ban_chat_member(chat_id, user_id)
            text = i18n.t_fmt("filter_banned_warns", lang, {"warns": str(warns)})
            await context.bot.send_message(chat_id, text)

        return False

    return True


async def handle_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message
    user_id = msg.from_user.id if msg.from_user else 0
    is_admin = await is_chat_admin(context.application, chat_id, user_id)

    settings = await db.get_settings(state.db, chat_id)

    if settings.rules:
        full = f"{i18n.t("rules_title", lang)}\n\n{settings.rules}"
        if is_admin:
            await msg.reply_text(full, reply_markup=rules_keyboard(lang))
        else:
            await msg.reply_text(full)
    else:
        if is_admin:
            state.pending_rules.add(chat_id)
            await msg.reply_text(i18n.t("rules_prompt", lang))
        else:
            await msg.reply_text(i18n.t("rules_none", lang))
