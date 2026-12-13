# blurt

Telegram chat manager bot (iris-level). Russian/English i18n. Includes chat moderation,
clan/ladder systems, social interactions, fun commands, voice transcription and TTS.

## Project layout

- **Bot**: `main.py` (entry point), `src/` (handlers, db, i18n, filters, voice transcription)
- **TTS**: `tts/` (espeak-ng, pico, sam engines)
- **Backend**: python-telegram-bot, aiosqlite, aiohttp, funasr/torch

## Voice pipeline

Two stages, no queue and no LLM: `src/bot_handler.py` downloads the media and hands it
straight to the engine.

| Stage | Module | What it does |
| ----- | ------ | ------------ |
| 1. Convert | `src/audio_processor.py` | `ffmpeg` decode of Telegram media (voice note ogg/opus, video note mp4/aac) to 16 kHz mono wav |
| 2. STT | `src/stt_engine.py` | `funasr.AutoModel` with **SenseVoiceSmall** (`iic/SenseVoiceSmall`) + FSMN VAD (`max_single_segment_time=30000`), `language="auto"`, `use_itn=True`, `batch_size_s=60`; service tags (`<\|HAPPY\|>`, `<\|BGM\|>`, …) are stripped; inference runs in a worker thread (`asyncio.to_thread`) behind a lock, so the event loop never blocks and concurrent voice notes never touch the model at once |
| 3. Reply | `src/bot_handler.py` | empty transcript → no reply, otherwise the raw text is sent as-is (no prompt, no post-processing, no hallucination gates) |

## Requirements

- Python 3.12+ (production runs 3.14)
- `ffmpeg` on `PATH`
- `pip install -r requirements.txt`

## Models

No model files are tracked in the repo; both checkpoints are fetched from ModelScope on
first start and cached under `MODELSCOPE_CACHE` (production points it at
`.cache/modelscope/` in this directory):

- `iic/SenseVoiceSmall`
- `iic/speech_fsmn_vad_zh-cn-16k-common-pytorch`

## Setup

```bash
cp .env.example .env        # fill in your token
pip install -r requirements.txt
python main.py
```

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Description | Default |
| -------- | ----------- | ------- |
| `BOT_TOKEN` | Telegram bot token (required) | (none) |
| `BOT_API_URL` | Local Telegram Bot API server | (none) |
| `DB_PATH` | SQLite database path | `blurt.db` |
| `MODELSCOPE_CACHE` | where SenseVoice/VAD weights are downloaded to | `~/.cache/modelscope` |

## Container

The repo ships a distroless `Containerfile`:

```bash
podman build -t docker.io/d7tun6/blurt-bot:latest .
podman run --rm --userns=keep-id -v ./userdata:/data docker.io/d7tun6/blurt-bot:latest
```

Code in the image is read-only at runtime; the database and the
model cache live in the `/data` mount. The pico TTS engine needs a
`nanotts` binary that is not in the image; espeak-ng is the default.

## Run

```bash
python main.py
```

## License

WTFPL. Do whatever the fuck you want with it.
