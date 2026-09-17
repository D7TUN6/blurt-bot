# blurt

Telegram chat manager bot (iris-level). Russian/English i18n. Includes chat moderation, clan/ladder systems, social interactions, fun commands, voice transcription (SenseVoice) and TTS.

## Project layout

- **Bot**: `main.py` (entry point), `src/` (handlers, db, i18n, filters, transcription)
- **TTS**: `tts/` (espeak-ng, pico, sam engines)
- **Backend**: python-telegram-bot, aiosqlite, aiohttp
- **Models**: SenseVoice (ONNX) transcription, GigaAM punctuation

> `models/` are large binary downloads and are **not** tracked. Download them separately and point the bot at them via `SENSEVOICE_MODEL`.

## Requirements

- Python 3.12+
- `pip install -r requirements.txt`
- `onnxruntime` for voice transcription, `espeak-ng`/`ffmpeg` for TTS

## Setup

```bash
cp .env.example .env        # fill in your token
pip install -r requirements.txt
python main.py
```

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable            | Description                                     | Default          |
| ------------------- | ----------------------------------------------- | ---------------- |
| `BOT_TOKEN`         | Telegram bot token (required)                   | (none)           |
| `BOT_API_URL`       | Local Telegram Bot API server (optional)        | (none)           |
| `DB_PATH`           | SQLite database path                            | `blurt.db`       |
| `SENSEVOICE_MODEL`  | Path to SenseVoice/GigaAM ONNX model directory  | (none)           |
| `OLLAMA_HOST`       | Ollama endpoint for LLM-based filtering         | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL`      | Ollama model used by the filter                 | `mistral:7b-instruct` |
| `BLURT_MODEL_IDLE_TTL` | Model auto-unload idle timeout (s)           | `600`            |

## Run

```bash
python main.py
```

## License

WTFPL. Do whatever the fuck you want with it.