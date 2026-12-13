from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState


async def handle_clan(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    user_id = msg.from_user.id if msg.from_user else 0
    parts = args.split()

    if not parts:
        await msg.reply_text(i18n.t("clan_usage", lang))
        return

    sub = parts[0]

    if sub == "create":
        if len(parts) < 2:
            await msg.reply_text(i18n.t("error_reply_target", lang))
            return

        name = parts[1]
        existing = await db.get_clan_by_owner(state.db, chat_id, user_id)
        if existing:
            await msg.reply_text(i18n.t("clan_exists", lang))
            return

        try:
            await db.create_clan(state.db, chat_id, name, user_id)
            text = i18n.t_fmt("clan_created", lang, {"name": name})
            await msg.reply_text(text)
        except Exception:
            await msg.reply_text(i18n.t("clan_name_taken", lang))

    elif sub == "join":
        existing = await db.get_clan_by_member(state.db, chat_id, user_id)
        if existing:
            await msg.reply_text(i18n.t("clan_exists", lang))
            return

        clan_id = None
        if len(parts) >= 2:
            try:
                clan_id = int(parts[1])
            except ValueError:
                pass

        if clan_id is None:
            cursor = await state.db.execute(
                "SELECT c.id FROM clans c WHERE c.chat_id = ? LIMIT 1", (chat_id,)
            )
            row = await cursor.fetchone()
            if row:
                clan_id = row[0]

        if clan_id is None:
            await msg.reply_text(i18n.t("clan_not_found", lang))
            return

        members = await db.get_clan_members(state.db, clan_id)
        if len(members) >= 20:
            await msg.reply_text(i18n.t("clan_full", lang))
            return

        await db.join_clan(state.db, clan_id, user_id)
        clan_name = await db.get_clan_name(state.db, clan_id)
        text = i18n.t_fmt("clan_joined", lang, {"name": clan_name})
        await msg.reply_text(text)

    elif sub == "leave":
        if await db.leave_clan(state.db, user_id):
            await msg.reply_text(i18n.t("clan_left", lang))
        else:
            await msg.reply_text(i18n.t("clan_no_clan", lang))

    elif sub == "info":
        member_info = await db.get_clan_by_member(state.db, chat_id, user_id)
        if member_info:
            clan, member = member_info
            members = await db.get_clan_members(state.db, clan.id)
            owner_name = await db.get_clan_name(state.db, clan.id)
            text = i18n.t_fmt("clan_info", lang, {
                "name": clan.name,
                "owner": owner_name,
                "members": str(len(members)),
                "level": str(clan.level),
                "balance": str(clan.balance),
            })
            await msg.reply_text(text)
        else:
            await msg.reply_text(i18n.t("clan_no_clan", lang))

    else:
        await msg.reply_text(i18n.t("clan_usage", lang))
