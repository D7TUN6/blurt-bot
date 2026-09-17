from .base import BaseTTSEngine


class EspeakEngine(BaseTTSEngine):
    default_voice = "ru"
    name = "espeak"

    async def _build_cmd(self, text: str, wav_path: str, voice: str, pitch: int, speed: int, mode: str) -> list[str]:
        espeak_pitch = max(0, min(99, int(pitch * 99 / 200)))
        espeak_speed = max(80, min(450, int(80 + (speed - 0) * (450 - 80) / 200)))
        voice = voice or self.default_voice
        return [
            "espeak-ng", "-v", voice,
            "-p", str(espeak_pitch),
            "-s", str(espeak_speed),
            "-w", wav_path,
            text,
        ]
