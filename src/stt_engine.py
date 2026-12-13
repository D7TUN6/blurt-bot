"""SenseVoiceSmall STT through funasr, behind a lock in a worker thread.

Model tag tokens are stripped and the language is auto-detected,
so no prompt or post-processing is needed.
"""

import asyncio
import re
import threading

import torch
from funasr import AutoModel
from loguru import logger

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

VAD_MODEL = "iic/speech_fsmn_vad_zh-cn-16k-common-pytorch"
MAX_SINGLE_SEGMENT_MS = 30000
BATCH_SIZE_S = 60

_TAG_RE = re.compile(r"<\|.*?\|>")


class SenseVoiceEngine:
    """SenseVoiceSmall + FSMN VAD, loaded once and reused."""

    name = "sensevoicesmall"

    def __init__(self, device: str = DEVICE):
        self.device = device
        self._model = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()

    def _ensure_loaded(self):
        if self._model is not None:
            return self._model
        with self._load_lock:
            if self._model is not None:
                return self._model
            logger.info("loading sensevoicesmall model...")
            self._model = AutoModel(
                model="iic/SenseVoiceSmall",
                vad_model=VAD_MODEL,
                vad_kwargs={"max_single_segment_time": MAX_SINGLE_SEGMENT_MS},
                trust_remote_code=True,
                device=self.device,
                disable_update=True,
            )
            logger.info(f"sensevoicesmall loaded on {self.device}")
            return self._model

    def warmup(self) -> None:
        """Blocking model load; call it from a worker thread, never the loop."""
        self._ensure_loaded()

    def _clean_tags(self, text: str) -> str:
        return _TAG_RE.sub("", text).strip()

    def _transcribe_sync(self, audio_path: str) -> str:
        model = self._ensure_loaded()
        with self._infer_lock:
            res = model.generate(
                input=audio_path,
                cache={},
                language="auto",
                use_itn=True,
                batch_size_s=BATCH_SIZE_S,
            )
        if res and len(res) > 0:
            return self._clean_tags(res[0].get("text", ""))
        return ""

    async def transcribe(self, audio_path: str) -> str:
        # Синхронный инференс вынесен в отдельный поток, чтобы не блочить event loop.
        return await asyncio.to_thread(self._transcribe_sync, audio_path)


stt_service = SenseVoiceEngine()
