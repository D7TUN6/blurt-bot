import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TIMEOUT_SECS = 10


async def wav_to_ogg(wav_bytes: bytes) -> bytes:
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav_bytes)
        wav_path = f.name
    ogg_path = wav_path.replace(".wav", ".ogg")
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-i", wav_path,
            "-c:a", "libopus", "-b:a", "48k", "-f", "ogg",
            ogg_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=TIMEOUT_SECS)
        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            logger.error("ffmpeg failed rc=%d: %s", proc.returncode, err)
            raise RuntimeError(f"ffmpeg failed: {err}")
        return Path(ogg_path).read_bytes()
    except asyncio.TimeoutError:
        logger.error("ffmpeg timed out after %ds", TIMEOUT_SECS)
        raise RuntimeError("ffmpeg timed out")
    finally:
        for p in (wav_path, ogg_path):
            try:
                Path(p).unlink(missing_ok=True)
            except OSError:
                pass
