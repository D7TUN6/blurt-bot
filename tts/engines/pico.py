import logging

from .base import BaseTTSEngine
from .espeak import EspeakEngine

logger = logging.getLogger(__name__)

PICO_VOICES = {"en-us", "en-gb", "de-de", "es-es", "fr-fr", "it-it"}


class PicoEngine(BaseTTSEngine):
    default_voice = "en-GB"
    name = "pico"

    async def _build_cmd(self, text: str, wav_path: str, voice: str, pitch: int, speed: int, mode: str) -> list[str]:
        lang = (voice or self.default_voice).lower()
        if lang not in PICO_VOICES:
            logger.warning("pico: voice %s not supported, falling back to espeak", voice)
            fallback = EspeakEngine()
            return await fallback._build_cmd(text, wav_path, voice or "ru", pitch, speed, mode)
        pico_pitch = max(0.5, min(2.0, pitch / 100.0))
        pico_speed = max(0.2, min(5.0, speed / 50.0))
        return [
            "nanotts",
            "-v", voice or self.default_voice,
            "-o", wav_path,
            "-m",
            "--pitch", f"{pico_pitch:.2f}",
            "--speed", f"{pico_speed:.2f}",
        ]
