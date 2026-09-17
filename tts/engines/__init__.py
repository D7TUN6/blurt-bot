from .base import BaseTTSEngine
from .espeak import EspeakEngine
from .pico import PicoEngine
from .sam import SamEngine

_ENGINES: dict[str, type[BaseTTSEngine]] = {
    "espeak": EspeakEngine,
    "pico": PicoEngine,
    "sam": SamEngine,
}


def get_engine(name: str) -> BaseTTSEngine:
    cls = _ENGINES.get(name.lower())
    if cls is None:
        cls = EspeakEngine
    return cls()


def list_engines() -> list[str]:
    return list(_ENGINES.keys())


__all__ = ["BaseTTSEngine", "EspeakEngine", "PicoEngine", "SamEngine", "get_engine", "list_engines"]
