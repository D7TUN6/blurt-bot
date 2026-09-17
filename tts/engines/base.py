import abc
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TIMEOUT_SECS = 10


class BaseTTSEngine(abc.ABC):
    default_voice: str = ""
    name: str = "base"

    @abc.abstractmethod
    async def _build_cmd(self, text: str, wav_path: str, voice: str, pitch: int, speed: int, mode: str) -> list[str]:
        ...

    async def generate(self, text: str, voice: str, pitch: int, speed: int, mode: str) -> bytes:
        wav_path = str(Path("/tmp") / f"tts_{id(text)}.wav")
        try:
            cmd = await self._build_cmd(text, wav_path, voice, pitch, speed, mode)
            logger.info("[%s] cmd: %s", self.name, ' '.join(cmd))
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(input=text.encode()),
                timeout=TIMEOUT_SECS,
            )
            if proc.returncode != 0:
                err = stderr.decode(errors="replace").strip()
                logger.error("[%s] failed rc=%d: %s", self.name, proc.returncode, err)
                raise RuntimeError(f"{self.name} failed: {err}")
            return Path(wav_path).read_bytes()
        except asyncio.TimeoutError:
            logger.error("[%s] timed out after %ds", self.name, TIMEOUT_SECS)
            raise RuntimeError(f"{self.name} timed out")
        finally:
            try:
                Path(wav_path).unlink(missing_ok=True)
            except OSError:
                pass
