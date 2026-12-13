# blurt

Telegram chat manager bot (iris-level). Russian/English i18n. Includes chat moderation,
clan/ladder systems, social interactions and fun commands.

## Project layout

- **Bot**: `main.py` (entry point), `src/` (handlers, db, i18n, middleware)
- **Backend**: python-telegram-bot, aiosqlite, aiohttp

## Requirements

- Python 3.12+ (production runs 3.14)
- `pip install -r requirements.txt`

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

## Container

The repo ships a distroless `Dockerfile`:

```bash
podman build -t docker.io/d7tun6/blurt-bot:latest .
podman run --rm --userns=keep-id -v ./userdata:/data docker.io/d7tun6/blurt-bot:latest
```

Code in the image is read-only at runtime; the database lives
in the `/data` mount.

## Run

```bash
python main.py
```

## License

WTFPL. Do whatever the fuck you want with it.
