from telegram import Update
from telegram.ext import ContextTypes

from botcommon import FORCE_REPLY, stats_message

BOT_NAME = "blurt"


async def handle_force(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if msg is None:
        return
    await msg.reply_text(FORCE_REPLY)


async def handle_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if msg is None:
        return
    await msg.reply_text(stats_message(BOT_NAME))
