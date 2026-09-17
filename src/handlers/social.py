import logging
from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState


async def handle_karma(update: Update, context: ContextTypes.DEFAULT_TYPE):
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

    karma = await db.get_karma(state.db, target.id)
    name = target.username or ""
    text = i18n.t_fmt("karma_current", lang, {"user": f"@{name}", "karma": str(karma)})
    await msg.reply_text(text)


async def try_karma(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    msg = update.message
    text = (msg.text or "").strip()

    delta = None
    if text == "+":
        delta = 1
    elif text == "-":
        delta = -1

    if delta is None:
        return False

    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    from_id = msg.from_user.id if msg.from_user else 0

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        return False

    if target.id == from_id:
        await msg.reply_text(i18n.t("karma_no_self", lang))
        return True

    old_karma = await db.get_karma(state.db, target.id)
    new_karma = await db.change_karma(state.db, chat_id, from_id, target.id, delta)
    name = target.username or ""
    text = i18n.t_fmt("karma_changed", lang, {
        "user": f"@{name}", "old": str(old_karma), "new": str(new_karma),
    })
    await msg.reply_text(text)
    return True


async def try_rp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    settings = await db.get_settings(state.db, chat_id)

    if not settings.rp_enabled:
        return False

    msg = update.message
    text = (msg.text or "").strip()
    if not text:
        return False

    lower = text.lower()
    words = lower.split()
    verb = words[0] if words else ""

    actions = await db.get_rp_actions(state.db)
    action_names = [a[0] for a in actions]

    matched = None
    if verb in action_names:
        matched = verb
    else:
        for name in action_names:
            if len(name) > len(verb) and name.startswith(verb) and name[len(verb)] == '_':
                matched = name
                break

    if not matched:
        return False

    rest = lower[len(verb):].strip()
    if rest and not rest.startswith('@'):
        return False

    from_user = msg.from_user
    if not from_user:
        return False

    target_user = None
    if msg.reply_to_message and msg.reply_to_message.from_user:
        target_user = msg.reply_to_message.from_user
    else:
        if msg.entities:
            for e in msg.entities:
                if e.type == "text_mention":
                    target_user = e.user
                    break

    if not target_user:
        return False

    if from_user.id == target_user.id:
        return False

    lang = await db.get_lang(state.db, chat_id)
    from_name = from_user.username or from_user.first_name or ""
    target_name = target_user.username or target_user.first_name or ""
    conjugated = _conjugate(matched)

    action_text = i18n.t_fmt("rp_action", lang, {
        "from": from_name, "action": conjugated, "to": target_name,
    })
    await msg.reply_text(action_text)
    return True


def _conjugate(action: str) -> str:
    mapping = {
        "обнять": "обнял",
        "поцеловать": "поцеловал",
        "ударить": "ударил",
        "погладить": "погладил",
        "ущипнуть": "ущипнул",
        "похвалить": "похвалил",
        "обидеть": "обидел",
        "покормить": "покормил",
        "поцеловать_в_щёку": "поцеловал в щёку",
        "схватить_за_руку": "схватил за руку",
        "убить": "убил",
        "трахнуть": "трахнул",
        "изнасиловать": "изнасиловал",
        "выебать": "выебал",
        "подрочить": "подрочил",
        "отсосать": "отсосал",
    }
    return mapping.get(action, action)


async def handle_top_karma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    top = await db.get_top_karma(state.db, 10)
    if not top:
        await msg.reply_text(i18n.t("karma_top", lang).replace("{list}", "—"))
        return

    lines = [i18n.t_fmt("karma_top_line", lang, {
        "place": str(i + 1), "uid": str(uid), "karma": str(karma),
    }) for i, (uid, karma) in enumerate(top)]

    text = i18n.t_fmt("karma_top", lang, {"list": "\n".join(lines)})
    await msg.reply_text(text)


async def handle_rel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    from_user = msg.from_user
    if not from_user:
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else from_user
    rel = await db.get_relationship(state.db, chat_id, from_user.id, target.id)

    from_name = from_user.username or ""
    target_name = target.username or ""

    if rel:
        text = i18n.t_fmt("rel_current", lang, {
            "user1": f"@{from_name}", "user2": f"@{target_name}",
            "type": rel[0], "level": str(rel[1]),
        })
    else:
        text = i18n.t_fmt("rel_none", lang, {"user1": f"@{from_name}", "user2": f"@{target_name}"})

    await msg.reply_text(text)


async def handle_marry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    from_user = msg.from_user
    if not from_user:
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        return

    if from_user.id == target.id:
        await msg.reply_text(i18n.t("marry_no_self", lang))
        return

    from_marriage = await db.get_marriage(state.db, chat_id, from_user.id)
    if from_marriage:
        await msg.reply_text(i18n.t("marry_already", lang))
        return

    target_marriage = await db.get_marriage(state.db, chat_id, target.id)
    if target_marriage:
        await msg.reply_text(i18n.t("marry_target_busy", lang))
        return

    await db.marry(state.db, chat_id, from_user.id, target.id)

    from_name = from_user.username or ""
    target_name = target.username or ""
    text = i18n.t_fmt("marry_done", lang, {
        "user1": f"@{from_name}", "user2": f"@{target_name}",
    })
    await msg.reply_text(text)


async def handle_divorce(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    from_user = msg.from_user
    if not from_user:
        return

    if await db.divorce(state.db, chat_id, from_user.id):
        await msg.reply_text(i18n.t("divorce_done", lang))
    else:
        await msg.reply_text(i18n.t("divorce_none", lang))


async def handle_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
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

    coins = await db.get_coins(state.db, target.id)
    name = target.username or ""
    text = i18n.t_fmt("coins_current", lang, {"user": f"@{name}", "coins": str(coins)})
    await msg.reply_text(text)


async def handle_give(update: Update, context: ContextTypes.DEFAULT_TYPE, args: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    from_user = msg.from_user
    if not from_user:
        return

    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if not target:
        return

    if from_user.id == target.id:
        await msg.reply_text(i18n.t("coins_no_self", lang))
        return

    try:
        amount = int(args.strip())
        if amount <= 0:
            return
    except ValueError:
        return

    from_coins = await db.get_coins(state.db, from_user.id)
    if from_coins < amount:
        await msg.reply_text(i18n.t("coins_insufficient", lang))
        return

    await db.change_coins(state.db, from_user.id, -amount)
    new_balance = await db.change_coins(state.db, target.id, amount)

    from_name = from_user.username or ""
    target_name = target.username or ""
    text = i18n.t_fmt("coins_given", lang, {
        "from": f"@{from_name}", "amount": str(amount),
        "to": f"@{target_name}", "balance": str(new_balance),
    })
    await msg.reply_text(text)


async def handle_top_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    top = await db.get_top_coins(state.db, 10)
    if not top:
        await msg.reply_text(i18n.t("coins_top", lang).replace("{list}", "—"))
        return

    lines = [i18n.t_fmt("coins_top_line", lang, {
        "place": str(i + 1), "uid": str(uid), "coins": str(coins),
    }) for i, (uid, coins) in enumerate(top)]

    text = i18n.t_fmt("coins_top", lang, {"list": "\n".join(lines)})
    await msg.reply_text(text)
