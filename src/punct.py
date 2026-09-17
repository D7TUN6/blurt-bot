import json
import os
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import onnxruntime as ort
    HAS_ORT = True
except ImportError:
    HAS_ORT = False

MAX_SEQ = 512
UNK_ID = 100
WORD_LIMIT = 150
IDX2PUNCT = ['\0', '.', ',', '-', '!', '?', '_']


def _session_options() -> ort.SessionOptions:
    opts = ort.SessionOptions()
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    return opts


class SileroPunct:
    def __init__(self, model_dir: str):
        if not HAS_ORT:
            raise RuntimeError("onnxruntime not installed")

        model_dir = Path(model_dir)
        model_path = model_dir / "model.onnx"
        vocab_path = model_dir / "tokenizer.json"

        self.session = ort.InferenceSession(str(model_path), sess_options=_session_options())

        with open(vocab_path, "r", encoding="utf-8") as f:
            tj = json.load(f)

        self.uni_vocab = {k: int(v) for k, v in tj.get("uni_vocab", {}).items()}
        self.vocab = {k: int(v) for k, v in tj.get("vocab", {}).items()}
        self.ids_to_tokens = {int(k): v for k, v in tj.get("ids_to_tokens", {}).items()}
        self.punct2index = set(tj.get("punct2index", {}).keys())

        self.uni_symbols = set()
        for u in self.uni_vocab:
            for c in _unitoken_into_token(u):
                self.uni_symbols.add(c)

        self.cls_token = tj.get("cls_token", "")
        self.sep_token = tj.get("sep_token", "")
        self.unk_token = tj.get("unk_token", "")
        self.language = 3

    def enhance(self, text: str) -> str:
        if len(text.split()) < WORD_LIMIT:
            result = self._enhance_block(text)
        else:
            result = self._enhance_long(text)
        return result.replace('_', ' —').strip()

    def _enhance_block(self, text: str) -> str:
        processed = _process_unicode(text, self.uni_symbols)
        ids = self._tokenize(processed)
        if len(ids) < 3:
            return ""
        punct, capital = self._run(ids)
        n = len(ids)
        raw = [self.ids_to_tokens.get(i, self.unk_token) for i in ids]
        tokens = [_unitoken_into_token(t) for t in raw]
        out = _enhance_tokens(tokens[1:n-1], punct[1:n-1], capital[1:n-1])
        return _tokens_to_string(out, self.punct2index)

    def _enhance_long(self, text: str) -> str:
        words = text.split()
        result = []
        i = 0
        while i < len(words):
            to = min(i + WORD_LIMIT, len(words))
            block = ' '.join(words[i:to])
            enhanced = self._enhance_block(block)
            enhanced_words = enhanced.split()

            symbols = ''.join(w[-1] for w in enhanced_words if w)
            ind = 0
            for sep in ['.', '!', '?']:
                pos = symbols.rfind(sep)
                if pos >= 0:
                    ind = max(ind, pos + 1)
            ind += enhanced.count('-')
            ind = min(ind, len(enhanced_words))
            if ind == 0:
                ind = len(enhanced_words)

            result.extend(enhanced_words[:ind])
            i += ind

        return ' '.join(result)

    def _tokenize(self, text: str) -> list:
        ids = [self._token_to_id(self.cls_token)]
        for word in text.strip().split():
            for piece in self._wordpiece_tokenize(word):
                ids.append(self._token_to_id(piece))
        ids.append(self._token_to_id(self.sep_token))
        return ids

    def _token_to_id(self, tok: str) -> int:
        if tok in self.uni_vocab:
            return self.uni_vocab[tok]
        if tok in self.vocab:
            return self.vocab[tok]
        return UNK_ID

    def _wordpiece_tokenize(self, word: str) -> list:
        chars = _split_into_chars(word)
        if len(chars) > 100:
            return [self.unk_token]

        sub = []
        start = 0
        is_bad = False

        while not is_bad and start < len(chars):
            end0 = len(chars)
            cur = None

            while start < end0:
                substr = ''.join(chars[start:end0])
                substr0 = f"##{substr}" if start > 0 else substr
                usubstr = _token_into_unitoken(substr0)

                if usubstr in self.uni_vocab:
                    cur = usubstr
                    break
                if substr0 in self.vocab:
                    cur = substr0
                    break
                end0 -= 1

            if cur is not None:
                sub.append(cur)
                start = end0
            else:
                is_bad = True

        return [self.unk_token] if is_bad else sub

    def _run(self, ids: list) -> tuple:
        n = min(len(ids), MAX_SEQ)

        x = np.zeros((1, MAX_SEQ), dtype=np.int64)
        am = np.zeros((1, MAX_SEQ), dtype=np.int64)
        lan = np.array([[[self.language]]], dtype=np.int64)

        x[0, :n] = ids[:n]
        for i in range(n):
            am[0, i] = 1

        inputs = {
            self.session.get_inputs()[0].name: x,
            self.session.get_inputs()[1].name: am,
            self.session.get_inputs()[2].name: lan,
        }

        punct_out, cap_out = self.session.run(None, inputs)

        punct_am = []
        cap_am = []
        for t in range(n):
            punct_am.append(int(np.argmax(punct_out[0, t])))
            cap_am.append(int(np.argmax(cap_out[0, t])))

        return punct_am, cap_am


def _tokens_to_string(tokens: list, punct2index: set) -> str:
    parts = []
    for t in tokens:
        if t in punct2index:
            parts.append(f"##{t}")
        else:
            parts.append(t)
    s = ' '.join(parts)
    s = s.replace(" ##", "")
    s = s.replace("- ", "-")
    return s.strip()


def _enhance_tokens(tokens: list, punct: list, capital: list) -> list:
    out = []
    sentence_end = False

    for i in range(len(tokens)):
        token = tokens[i]
        c = capital[i]

        if sentence_end:
            if c == 0:
                c = 1
            sentence_end = False

        if c == 1:
            chars = list(token)
            first_alnum = chars and chars[0].isalnum()
            if first_alnum:
                token = chars[0].upper() + ''.join(chars[1:])
            elif len(chars) >= 3:
                token = f"##{chars[2].upper()}" + ''.join(chars[3:])
        elif c == 2:
            token = token.upper()

        out.append(token)

        p = punct[i]
        if 1 <= p <= 6:
            symbol = IDX2PUNCT[p]
            out.append(symbol)
            if symbol in ('.', '!', '?'):
                sentence_end = True

    return out


def _process_unicode(text: str, uni_symbols: set) -> str:
    out = []
    for c in text:
        if ord(c) < 127:
            out.append(c)
        elif c not in uni_symbols:
            out.append('&')
        else:
            out.append(f"{{{ord(c)}}}")
    return ''.join(out)


def _is_transformed_char(s: str) -> bool:
    if len(s) < 2 or s[0] != '{' or s[-1] != '}':
        return False
    inner = s[1:-1]
    return inner.isdigit() and len(inner) > 0


def _split_into_chars(text: str) -> list:
    if _is_transformed_char(text):
        return [text]

    out = []
    buf = []
    uni = False

    for c in text:
        if not uni:
            if c != '{':
                out.append(c)
            else:
                buf.append(c)
                uni = True
        elif c.isdigit():
            buf.append(c)
        elif c == '}':
            buf.append(c)
            out.append(''.join(buf))
            buf.clear()
            uni = False

    return out


def _token_into_unitoken(token: str) -> str:
    out = []
    uni = False
    for c in token:
        uni0 = c == '{' or uni
        is_bare = c == '#' or (uni0 and c in '{1234567890}')
        if is_bare:
            out.append(c)
            uni = uni0 and c != '}'
        else:
            out.append(f"{{{ord(c)}}}")
    return ''.join(out)


def _unitoken_into_token(unitoken: str) -> str:
    token = []
    for c in _split_into_chars(unitoken):
        if _is_transformed_char(c):
            code = int(c[1:-1])
            ch = chr(code)
            token.append(ch)
        else:
            token.append(c)
    return ''.join(token)
