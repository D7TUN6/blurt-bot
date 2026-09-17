import asyncio
import ctypes
import gc
import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import onnxruntime as ort
    HAS_ORT = True
except ImportError:
    HAS_ORT = False

SAMPLE_RATE = 16000
VAD_RMS_THRESHOLD = 0.01
VAD_WINDOW_MS = 300
UNLOAD_TTL = float(os.environ.get("BLURT_MODEL_IDLE_TTL", "600"))
UNLOAD_INTERVAL = float(os.environ.get("BLURT_MODEL_IDLE_CHECK", "60"))


def _session_options() -> ort.SessionOptions:
    opts = ort.SessionOptions()
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    return opts


class Transcriber:
    def __init__(self, model_dir: str):
        if not HAS_ORT:
            raise RuntimeError("onnxruntime not installed")

        self._model_dir = Path(model_dir)
        self._punct_dir = self._model_dir / "punct"

        self.vocab = [
            " ", "а", "б", "в", "г", "д", "е", "ж", "з",
            "и", "й", "к", "л", "м", "н", "о", "п",
            "р", "с", "т", "у", "ф", "х", "ц", "ч",
            "ш", "щ", "ъ", "ы", "ь", "э", "ю", "я",
        ]

        self.preprocessor = None
        self.model = None
        self.punctuator = None
        self._loaded = False
        self._in_use = 0
        self._last_use = 0.0
        self._lock = asyncio.Lock()
        self.idle_ttl = UNLOAD_TTL

    @property
    def loaded(self) -> bool:
        return self._loaded

    async def _ensure_loaded(self):
        async with self._lock:
            if self._loaded:
                return
            model_dir = self._model_dir
            self.preprocessor = ort.InferenceSession(
                str(model_dir / "gigaam.onnx"), sess_options=_session_options()
            )
            self.model = ort.InferenceSession(
                str(model_dir / "v3_ctc.int8.onnx"), sess_options=_session_options()
            )
            self._loaded = True
            logging.getLogger(__name__).info("transcriber models loaded")

    def _load_punctuator(self):
        if self.punctuator is not None:
            return
        if not (self._punct_dir / "model.onnx").exists():
            return
        try:
            from .punct import SileroPunct
            self.punctuator = SileroPunct(str(self._punct_dir))
            logging.getLogger(__name__).info("silero punct model loaded lazily")
        except Exception as e:
            logging.getLogger(__name__).info(f"silero punct disabled: {e}")

    def _touch(self):
        self._last_use = time.monotonic()

    def unload(self):
        if not self._loaded:
            return
        self.preprocessor = None
        self.model = None
        self.punctuator = None
        self._loaded = False
        self._last_use = 0.0
        gc.collect()
        try:
            ctypes.CDLL(None).malloc_trim(0)
        except (OSError, AttributeError):
            pass
        logging.getLogger(__name__).info("transcriber models unloaded")

    def maybe_unload(self):
        if not self._loaded:
            return
        if self._in_use > 0:
            return
        if time.monotonic() - self._last_use < self.idle_ttl:
            return
        self.unload()

    def enhance_punctuation(self, text: str) -> Optional[str]:
        self._touch()
        self._load_punctuator()
        if self.punctuator:
            try:
                out = self.punctuator.enhance(text)
                if out.strip():
                    return out
            except Exception:
                pass
        return _punctuate(text)

    async def transcribe(self, media_path: str) -> Optional[str]:
        await self._ensure_loaded()
        self._in_use += 1
        try:
            pcm = await _convert_to_pcm(media_path)
            if not pcm:
                return None
            if not _has_speech(pcm):
                return None

            result = self._run_inference(pcm)
            trimmed = result.strip() if result else ""
            return trimmed if trimmed else None
        finally:
            self._in_use -= 1
            self._touch()

    def _run_inference(self, pcm: list) -> str:
        waveforms = np.array([pcm], dtype=np.float32)
        waveforms_lens = np.array([len(pcm)], dtype=np.int64)

        preproc_inputs = list(self.preprocessor.get_inputs())

        preproc_results = self.preprocessor.run(None, {
            preproc_inputs[0].name: waveforms,
            preproc_inputs[1].name: waveforms_lens,
        })

        features = preproc_results[0]
        features_lens = preproc_results[1]

        model_inputs = list(self.model.get_inputs())

        model_results = self.model.run(None, {
            model_inputs[0].name: features,
            model_inputs[1].name: features_lens,
        })

        logits_3d = model_results[0]
        output_len = logits_3d.shape[1]
        vocab_size = logits_3d.shape[2]

        return _ctc_greedy_decode(logits_3d, output_len, vocab_size, self.vocab)


def _ctc_greedy_decode(logits: np.ndarray, output_len: int, vocab_size: int, vocab: list) -> str:
    blank_id = vocab_size - 1
    result = []
    prev_id = blank_id

    for t in range(output_len):
        max_id = int(np.argmax(logits[0, t]))
        if max_id != blank_id and max_id != prev_id:
            if max_id < len(vocab):
                result.append(vocab[max_id])
        prev_id = max_id

    return ''.join(result).strip()


def _punctuate(text: str) -> Optional[str]:
    words = text.split()
    if not words:
        return None

    COMMA_BEFORE = [
        "что", "чтобы", "если", "когда", "потому", "поэтому", "который", "которая",
        "которое", "которые", "где", "куда", "откуда", "а", "но", "хотя", "ведь",
        "раз", "пока", "пусть", "лишь", "даже", "как", "чем", "чей", "чья", "чье",
        "чьи", "зато", "либо",
    ]
    COMMA_AFTER = [
        "короче", "ну", "вот", "клянусь", "блин", "вообще", "конечно", "наверное",
        "наверно", "правда", "честно", "кстати", "пожалуй", "походу", "типа",
        "видимо", "наверняка", "значит", "слушай", "слышь", "прикинь", "представь",
        "так", "в общем",
    ]
    MARKER2 = [
        "короче говоря", "ну вот", "так вот", "честно говоря", "вообще то",
    ]

    comma_after = [False] * len(words)
    i = 0
    while i < len(words):
        if i + 1 < len(words):
            pair = f"{words[i]} {words[i+1]}"
            if pair in MARKER2:
                comma_after[i + 1] = True
                i += 2
                continue
        if words[i] in COMMA_AFTER:
            comma_after[i] = True
        i += 1

    out = []
    for i, w in enumerate(words):
        is_last = i + 1 == len(words)
        prev_is_conj = i > 0 and words[i - 1] in COMMA_BEFORE

        leading_comma = (i > 0 and not prev_is_conj and w in COMMA_BEFORE
                         and not (w == "раз" and words[i - 1] == "еще"))
        trailing_comma = (not is_last and comma_after[i]
                          and (i + 1 >= len(words) or words[i + 1] not in COMMA_BEFORE))

        word_text = w.capitalize() if i == 0 else w

        if i == 0:
            out.append(word_text)
        elif leading_comma:
            out.append(f", {word_text}")
        else:
            out.append(f" {word_text}")

        if trailing_comma:
            out[-1] += ","

    result = ''.join(out)
    if result and result[-1] not in '.!?…':
        result += '.'

    return result


def _capitalize(word: str) -> str:
    if not word:
        return word
    return word[0].upper() + word[1:]


async def _convert_to_pcm(media_path: str) -> list:
    ext = Path(media_path).suffix.lstrip('.') or 'ogg'

    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error']
    if ext == 'mp4':
        cmd.extend(['-i', media_path, '-vn', '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1'])
    else:
        cmd.extend(['-i', media_path, '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1'])
    cmd.extend(['-f', 's16le', '-'])

    try:
        result = subprocess.run(cmd, capture_output=True, timeout=30)
        if result.returncode != 0:
            return []
        pcm_bytes = result.stdout
    except Exception:
        return []

    if len(pcm_bytes) < 2:
        return []

    samples = []
    for i in range(0, len(pcm_bytes) - 1, 2):
        val = int.from_bytes(pcm_bytes[i:i+2], 'little', signed=True)
        samples.append(val / 32768.0)

    return samples


def _has_speech(samples: list) -> bool:
    window_samples = SAMPLE_RATE * VAD_WINDOW_MS // 1000
    nonzero_windows = 0
    total_windows = 0

    for i in range(0, len(samples), window_samples):
        chunk = samples[i:i + window_samples]
        if len(chunk) < window_samples // 2:
            break
        sum_sq = sum(s * s for s in chunk)
        rms = (sum_sq / len(chunk)) ** 0.5
        total_windows += 1
        if rms >= VAD_RMS_THRESHOLD:
            nonzero_windows += 1

    if total_windows == 0:
        return False
    return nonzero_windows / total_windows >= 0.15
