import re

from .config import TTSConfig

MAX_TEXT_LEN = 300

_ENGINES = {"espeak", "pico", "sam"}


def _clean_text(raw: str) -> str:
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', raw)
    return text.strip()[:MAX_TEXT_LEN]


def _parse_posix(text: str) -> tuple[TTSConfig, str] | None:
    tokens = text.split()
    if not tokens or not tokens[0].startswith('-'):
        return None

    cfg = TTSConfig()
    i = 0
    while i < len(tokens) and tokens[i].startswith('-'):
        flag = tokens[i]
        if i + 1 >= len(tokens):
            break
        val = tokens[i + 1]
        if flag == '-e':
            cfg.engine = val.lower()
        elif flag == '-v':
            cfg.voice = val
        elif flag == '-m':
            cfg.mode = val.lower()
        elif flag == '-p':
            cfg.pitch = int(val)
        elif flag == '-s':
            cfg.speed = int(val)
        i += 2

    rest = _clean_text(' '.join(tokens[i:]))
    if not rest:
        return None
    cfg.text = rest
    return cfg, rest


def _parse_compact(text: str) -> tuple[TTSConfig, str] | None:
    space_idx = text.find(' ')
    if space_idx == -1:
        return None
    header = text[:space_idx]
    body = text[space_idx + 1:]

    if ':' not in header:
        return None

    parts = header.split(':')
    first = parts[0].lower()
    if first not in _ENGINES:
        return None

    cfg = TTSConfig(engine=first)
    if len(parts) > 1 and parts[1]:
        cfg.mode = parts[1].lower()
    if len(parts) > 2 and parts[2]:
        cfg.voice = parts[2]
    if len(parts) > 3 and parts[3].startswith('p') and parts[3][1:].isdigit():
        cfg.pitch = int(parts[3][1:])
    if len(parts) > 4 and parts[4].startswith('s') and parts[4][1:].isdigit():
        cfg.speed = int(parts[4][1:])

    rest = _clean_text(body)
    if not rest:
        return None
    cfg.text = rest
    return cfg, rest


def _parse_engine_first(text: str) -> tuple[TTSConfig, str] | None:
    tokens = text.split()
    if not tokens:
        return None
    first = tokens[0].lower()
    if first not in _ENGINES:
        return None

    cfg = TTSConfig(engine=first)
    i = 1
    while i < len(tokens) and tokens[i].startswith('-'):
        flag = tokens[i]
        if i + 1 >= len(tokens):
            break
        val = tokens[i + 1]
        if flag == '-v':
            cfg.voice = val
        elif flag == '-m':
            cfg.mode = val.lower()
        elif flag == '-p':
            cfg.pitch = int(val)
        elif flag == '-s':
            cfg.speed = int(val)
        else:
            break
        i += 2

    rest = _clean_text(' '.join(tokens[i:]))
    if not rest:
        return None
    cfg.text = rest
    return cfg, rest


def parse_say_args(raw_text: str) -> tuple[TTSConfig, str]:
    text = raw_text.strip()
    if not text:
        return TTSConfig(), ""

    posix = _parse_posix(text)
    if posix:
        return posix

    compact = _parse_compact(text)
    if compact:
        return compact

    engine_first = _parse_engine_first(text)
    if engine_first:
        return engine_first

    return TTSConfig(text=_clean_text(text)), _clean_text(text)
