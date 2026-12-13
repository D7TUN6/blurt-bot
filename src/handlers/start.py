from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState


def start_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(i18n.t("lang_en", "en"), callback_data="lang:en"),
        InlineKeyboardButton(i18n.t("lang_ru", "ru"), callback_data="lang:ru"),
    ]])


def settings_keyboard(lang: str, settings) -> InlineKeyboardMarkup:
    lang_label = {
        "en": i18n.t("kb_lang_en", lang),
        "ru": i18n.t("kb_lang_ru", lang),
    }.get(lang, i18n.t("kb_lang", lang))
    welcome_label = i18n.t("kb_welcome_on", lang) if settings.welcome_enabled else i18n.t("kb_welcome_off", lang)
    rp_label = i18n.t("kb_rp_on", lang) if settings.rp_enabled else i18n.t("kb_rp_off", lang)
    filters_on = settings.filters_links or settings.filters_invites
    filters_label = i18n.t("kb_filters_on", lang) if filters_on else i18n.t("kb_filters_off", lang)
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(lang_label, callback_data="settings:lang")],
        [
            InlineKeyboardButton(welcome_label, callback_data="settings:welcome"),
            InlineKeyboardButton(rp_label, callback_data="settings:rp"),
        ],
        [InlineKeyboardButton(filters_label, callback_data="settings:filters")],
    ])


def settings_language_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(i18n.t("lang_en", lang), callback_data="lang:en"),
            InlineKeyboardButton(i18n.t("lang_ru", lang), callback_data="lang:ru"),
        ],
        [InlineKeyboardButton(i18n.t("btn_back", lang), callback_data="settings:back")],
    ])


def rules_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(i18n.t("rules_edit", lang), callback_data="rules:edit"),
        InlineKeyboardButton(i18n.t("rules_delete", lang), callback_data="rules:delete"),
    ]])


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    await db.ensure_chat(state.db, chat_id)
    await update.message.reply_text(
        i18n.t("welcome", lang),
        reply_markup=start_keyboard(),
    )


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    await update.message.reply_text(i18n.t("help", lang))


async def handle_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    settings = await db.get_settings(state.db, chat_id)
    await update.message.reply_text(
        i18n.t("settings_title", lang),
        reply_markup=settings_keyboard(lang, settings),
    )


async def handle_lang_set(update: Update, context: ContextTypes.DEFAULT_TYPE, new_lang: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    if new_lang in ("en", "ru"):
        await db.set_lang(state.db, chat_id, new_lang)
        await update.message.reply_text(i18n.t("lang_set", new_lang))
    else:
        await update.message.reply_text(i18n.t("lang_invalid", "ru"))


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    q = update.callback_query
    data = q.data
    if not data:
        return

    chat_id = q.message.chat.id if q.message else 0

    if data.startswith("lang:"):
        lang = data[5:]
        if lang in ("en", "ru"):
            await db.set_lang(state.db, chat_id, lang)
            if q.message:
                await q.message.edit_text(i18n.t("lang_chosen", lang))
            await q.answer()

    elif data == "settings:lang":
        lang = await db.get_lang(state.db, chat_id)
        if q.message:
            kb = settings_language_keyboard(lang)
            await q.message.edit_text(i18n.t("settings_title", lang), reply_markup=kb)
        await q.answer()

    elif data == "settings:back":
        lang = await db.get_lang(state.db, chat_id)
        settings = await db.get_settings(state.db, chat_id)
        if q.message:
            kb = settings_keyboard(lang, settings)
            await q.message.edit_text(i18n.t("settings_title", lang), reply_markup=kb)
        await q.answer()

    elif data == "settings:welcome":
        lang = await db.get_lang(state.db, chat_id)
        settings = await db.get_settings(state.db, chat_id)
        new_val = not settings.welcome_enabled
        await db.update_setting_int(state.db, chat_id, "welcome_enabled", int(new_val))
        key = "settings_welcome_on" if new_val else "settings_welcome_off"
        settings = await db.get_settings(state.db, chat_id)
        if q.message:
            kb = settings_keyboard(lang, settings)
            await q.message.edit_text(i18n.t(key, lang), reply_markup=kb)
        await q.answer()

    elif data == "settings:rp":
        lang = await db.get_lang(state.db, chat_id)
        settings = await db.get_settings(state.db, chat_id)
        new_val = not settings.rp_enabled
        await db.update_setting_int(state.db, chat_id, "rp_enabled", int(new_val))
        key = "settings_rp_on" if new_val else "settings_rp_off"
        settings = await db.get_settings(state.db, chat_id)
        if q.message:
            kb = settings_keyboard(lang, settings)
            await q.message.edit_text(i18n.t(key, lang), reply_markup=kb)
        await q.answer()

    elif data == "settings:filters":
        lang = await db.get_lang(state.db, chat_id)
        settings = await db.get_settings(state.db, chat_id)
        new_val = not (settings.filters_links or settings.filters_invites)
        await db.update_setting_int(state.db, chat_id, "filters_links", int(new_val))
        await db.update_setting_int(state.db, chat_id, "filters_invites", int(new_val))
        key = "filters_on" if new_val else "filters_off"
        settings = await db.get_settings(state.db, chat_id)
        if q.message:
            kb = settings_keyboard(lang, settings)
            await q.message.edit_text(i18n.t(key, lang), reply_markup=kb)
        await q.answer()

    elif data == "rules:edit":
        lang = await db.get_lang(state.db, chat_id)
        user_id = q.from_user.id if q.from_user else 0
        from ..middleware import is_chat_admin
        if await is_chat_admin(context.application, chat_id, user_id):
            state.pending_rules.add(chat_id)
            if q.message:
                await q.message.edit_text(i18n.t("rules_prompt_edit", lang))
        await q.answer()

    elif data == "rules:delete":
        lang = await db.get_lang(state.db, chat_id)
        user_id = q.from_user.id if q.from_user else 0
        from ..middleware import is_chat_admin
        if await is_chat_admin(context.application, chat_id, user_id):
            await db.delete_rules(state.db, chat_id)
            if q.message:
                await q.message.edit_text(i18n.t("rules_deleted", lang))
        await q.answer()
