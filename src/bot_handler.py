"""Voice note handling: download -> ffmpeg -> SenseVoice -> transcript text.

No queue, no worker pool, no LLM stage: inference runs in a worker thread via
``asyncio.to_thread`` inside the engine, so the event loop never blocks.
``main.py`` sends whatever string this returns (``""`` means "stay silent").
"""

import os
import tempfile
from typing import Optional

from loguru import logger

from .audio_processor import convert_to_wav


async def handle_voice_media(msg, state) -> str:
    # Deferred import: a missing torch/funasr must not break the whole bot.
    try:
        from .stt_engine import stt_service
    except Exception as exc:
        logger.error("stt engine unavailable: {}", exc)
        return ""

    file_id, ext = _extract_file(msg)
    if not file_id:
        return ""

    try:
        remote = await state.app.bot.get_file(file_id)
    except Exception as exc:
        logger.error("failed to download voice file: {}", exc)
        return ""

    with tempfile.TemporaryDirectory(prefix="blurt_voice_") as tmp_dir:
        input_file = os.path.join(tmp_dir, f"input_media.{ext}")
        wav_file = os.path.join(tmp_dir, "prepared.wav")

        try:
            await remote.download_to_drive(input_file)
        except Exception as exc:
            logger.error("failed to download voice file: {}", exc)
            return ""

        if not await convert_to_wav(input_file, wav_file):
            logger.error("failed to convert audio")
            return ""

        try:
            text = await stt_service.transcribe(wav_file)
        except Exception as exc:
            logger.error("recognition failed: {}", exc)
            return ""

        if text:
            return text

        logger.info("empty transcription result")
        return ""


def _extract_file(msg) -> tuple[Optional[str], str]:
    if msg.voice:
        mime = (msg.voice.mime_type or "audio/ogg").split("/")[-1]
        return msg.voice.file_id, mime if mime in ("ogg", "oga", "opus", "mp3", "wav") else "ogg"
    if msg.video_note:
        return msg.video_note.file_id, "mp4"
    return None, "ogg"
