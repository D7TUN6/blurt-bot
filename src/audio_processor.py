"""Audio preparation: raw Telegram media -> 16 kHz mono wav for SenseVoice.

Telegram voice notes arrive as Ogg/Opus, video notes as MP4/AAC. ffmpeg does
the decode; nothing else (no DSP chain, no quality gates) happens here.
"""

import asyncio

from loguru import logger


async def convert_to_wav(input_path: str, output_path: str) -> bool:
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-i", input_path,
        "-ar", "16000",
        "-ac", "1",
        "-f", "wav",
        output_path,
    ]
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await process.wait()
    if process.returncode != 0:
        logger.error("ffmpeg failed ({}) for {}", process.returncode, input_path)
        return False
    return True
