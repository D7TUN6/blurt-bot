from dataclasses import dataclass


@dataclass
class TTSConfig:
    engine: str = "espeak"
    voice: str = ""
    mode: str = "normal"
    pitch: int = 100
    speed: int = 100
    text: str = ""

    def engine_voice(self, default_voice: str) -> str:
        return self.voice if self.voice else default_voice
