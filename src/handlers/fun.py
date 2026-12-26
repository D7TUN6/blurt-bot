import logging
import random
import subprocess
import tempfile
from pathlib import Path

import aiohttp
from telegram import Update
from telegram.ext import ContextTypes

from .. import db, i18n
from ..config import AppState

logger = logging.getLogger(__name__)


async def handle_ball(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    idx = random.randint(0, 9)
    answer = i18n.t(f"ball_{idx}", lang)
    await update.message.reply_text(answer)


async def handle_rep(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    msg = update.message
    if not text:
        if msg.reply_to_message and msg.reply_to_message.text:
            text = msg.reply_to_message.text
        else:
            text = ""

    if not text:
        return

    await msg.reply_text(text)


async def handle_say(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if not text and msg.reply_to_message:
        reply = msg.reply_to_message
        text = reply.text or reply.caption or ""

    if not text:
        await msg.reply_text(i18n.t("error_say_empty", lang))
        return

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_f:
        wav_path = wav_f.name
    ogg_path = wav_path.replace(".wav", ".ogg")

    try:
        status = subprocess.run(
            ["espeak-ng", "-v", "ru", "-w", wav_path, text],
            capture_output=True, timeout=30,
        )
        if status.returncode != 0:
            logger.error("espeak-ng failed: rc=%d stderr=%s", status.returncode, status.stderr.decode(errors="replace"))
            await msg.reply_text(i18n.t("error_tts", lang))
            return

        status = subprocess.run(
            ["ffmpeg", "-y", "-i", wav_path, "-c:a", "libopus", ogg_path],
            capture_output=True, timeout=30,
        )
        if status.returncode != 0:
            logger.error("ffmpeg failed: rc=%d stderr=%s", status.returncode, status.stderr.decode(errors="replace"))
            await msg.reply_text(i18n.t("error_tts", lang))
            return

        with open(ogg_path, "rb") as f:
            await msg.reply_voice(voice=f)
    except Exception as e:
        logger.error("handle_say error: %s", e, exc_info=True)
        await msg.reply_text(i18n.t("error_tts", lang))
    finally:
        for p in (wav_path, ogg_path):
            try:
                Path(p).unlink()
            except OSError:
                pass


async def handle_fox(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get("https://randomfox.ca/floof/") as resp:
                if resp.status != 200:
                    raise Exception("failed")
                data = await resp.json()
                url = data.get("image", "")
                if not url:
                    raise Exception("no image")
                await msg.reply_photo(photo=url, caption=i18n.t("fox_title", lang))
        except Exception:
            await msg.reply_text(i18n.t("error_image", lang))


async def handle_cat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get("https://api.thecatapi.com/v1/images/search") as resp:
                if resp.status != 200:
                    raise Exception("failed")
                data = await resp.json()
                url = data[0].get("url", "") if data else ""
                if not url:
                    raise Exception("no image")
                await msg.reply_photo(photo=url, caption=i18n.t("cat_title", lang))
        except Exception:
            await msg.reply_text(i18n.t("error_image", lang))


async def handle_dog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get("https://dog.ceo/api/breeds/image/random") as resp:
                if resp.status != 200:
                    raise Exception("failed")
                data = await resp.json()
                url = data.get("message", "")
                if not url:
                    raise Exception("no image")
                await msg.reply_photo(photo=url, caption=i18n.t("dog_title", lang))
        except Exception:
            await msg.reply_text(i18n.t("error_image", lang))


async def handle_calc(update: Update, context: ContextTypes.DEFAULT_TYPE, expr: str):
    state: AppState = context.application.bot_data["state"]
    chat_id = update.effective_chat.id
    lang = await db.get_lang(state.db, chat_id)
    msg = update.message

    if not expr:
        await msg.reply_text(i18n.t("error_calc_empty", lang))
        return

    normalized = expr.replace('×', '*').replace('÷', '/')
    try:
        val = _eval_simple(normalized)
        display = normalized.replace('*', '×').replace('/', '÷')
        title = i18n.t("calc_title", lang)
        text = f"{title}\n> `{display} = {val}`"
        await msg.reply_text(text, parse_mode="Markdown")
    except Exception:
        await msg.reply_text(i18n.t("error_calc_invalid", lang))


def _eval_simple(expr: str) -> float:
    tokens = _tokenize(expr)
    result, _ = _parse_expr(tokens, 0)
    return result


def _tokenize(expr: str) -> list:
    tokens = []
    current = []
    for c in expr:
        if c.isdigit() or c == '.':
            current.append(c)
        elif c in '+-*/()':
            if current:
                tokens.append(''.join(current))
                current.clear()
            tokens.append(c)
        elif c == ' ':
            if current:
                tokens.append(''.join(current))
                current.clear()
    if current:
        tokens.append(''.join(current))
    return tokens


def _parse_expr(tokens: list, pos: int) -> tuple:
    left, pos = _parse_term(tokens, pos)
    while pos < len(tokens):
        if tokens[pos] == '+':
            pos += 1
            right, pos = _parse_term(tokens, pos)
            left += right
        elif tokens[pos] == '-':
            pos += 1
            right, pos = _parse_term(tokens, pos)
            left -= right
        else:
            break
    return left, pos


def _parse_term(tokens: list, pos: int) -> tuple:
    left, pos = _parse_factor(tokens, pos)
    while pos < len(tokens):
        if tokens[pos] == '*':
            pos += 1
            right, pos = _parse_factor(tokens, pos)
            left *= right
        elif tokens[pos] == '/':
            pos += 1
            right, pos = _parse_factor(tokens, pos)
            if right == 0:
                raise ValueError("division by zero")
            left /= right
        else:
            break
    return left, pos


def _parse_factor(tokens: list, pos: int) -> tuple:
    if pos >= len(tokens):
        raise ValueError("unexpected end")
    if tokens[pos] == '(':
        pos += 1
        val, pos = _parse_expr(tokens, pos)
        if pos < len(tokens) and tokens[pos] == ')':
            pos += 1
        return val, pos
    if tokens[pos] == '-':
        pos += 1
        val, pos = _parse_factor(tokens, pos)
        return -val, pos
    if tokens[pos] == '+':
        pos += 1
        return _parse_factor(tokens, pos)
    val = float(tokens[pos])
    pos += 1
    return val, pos
