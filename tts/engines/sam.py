import logging
from pathlib import Path

from .base import BaseTTSEngine
from .espeak import EspeakEngine

logger = logging.getLogger(__name__)

SAM_BIN = str(Path(__file__).resolve().parent.parent.parent / "bin" / "sam")


class SamEngine(BaseTTSEngine):
    default_voice = ""
    name = "sam"

    async def _build_cmd(self, text: str, wav_path: str, voice: str, pitch: int, speed: int, mode: str) -> list[str]:
        if not Path(SAM_BIN).is_file():
            logger.warning("sam binary not found, falling back to espeak-ng")
            fallback = EspeakEngine()
            return await fallback._build_cmd(text, wav_path, voice or "en-us", pitch, speed, mode)
        sam_pitch = max(0, min(255, int(pitch * 255 / 200)))
        sam_speed = max(0, min(255, int(speed * 255 / 200)))
        cmd = [SAM_BIN, "-pitch", str(sam_pitch), "-speed", str(sam_speed)]
        if mode == "sing":
            cmd.append("-sing")
        cmd.extend(["-wav", wav_path, text])
        return cmd
