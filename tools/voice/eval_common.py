"""STT·TTS 평가 공통 도구: 파일명 해석, 지표(CER/WER), OpenAI 클라이언트(실제/모의), md 표 출력."""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parents[2]
_SRC = str(_ROOT / "src")
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)
from backend.core.voice_paths import ASSETS, DATA, DOCS, REPORTS, RESULTS, ROOT, SAMPLES  # noqa: F401  # noqa: E402


import json
import random
import re
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import numpy as np

RESULTS = RESULTS
REPORTS = REPORTS
LANGS = ("ko", "en")
AUDIO_EXT = (".wav", ".m4a", ".mp3", ".webm", ".ogg")


def load_cases() -> dict:
    data = json.loads((DATA / "test_multilang.json").read_text(encoding="utf-8"))
    return {c["id"]: c for c in data["stt_cases"]}


def load_domain_keywords(lang: str) -> list[str]:
    """게임 도메인 어휘(키워드 사전의 해당 언어 동의어 전체). 문장별 정답을 주는 것이 아니라 도메인 단어집을 주는 방식"""
    syn = json.loads((DATA / "keyword_synonyms.json").read_text(encoding="utf-8"))
    words = [w for cat, vals in syn.items() if not cat.startswith("_") for v in vals.values() for w in v.get(lang, [])]
    return list(dict.fromkeys(words))


def parse_recording(path: Path) -> dict | None:
    """S01_ko_cjy.wav / S01_ko_cjy_noise.wav → {id, lang, recorder, noise}. 규칙에 안 맞으면 None"""
    m = re.match(r"^(S\d{2})_(ko|en)_([A-Za-z0-9]+)(_noise)?$", path.stem)
    if not m:
        return None
    return {"id": m.group(1), "lang": m.group(2), "recorder": m.group(3).lower(), "noise": bool(m.group(4))}


def load_recorders() -> dict:
    p = DATA / "recorders.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _edit(a: list, b: list) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1]


def cer(ref: str, hyp: str) -> float:
    norm = lambda s: [c for c in s.lower() if c.isalnum()]
    r = norm(ref)
    return _edit(r, norm(hyp)) / max(len(r), 1)


def wer(ref: str, hyp: str) -> float:
    tok = lambda s: re.findall(r"[a-z0-9']+", s.lower())
    r = tok(ref)
    return _edit(r, tok(hyp)) / max(len(r), 1)


def error_rate(lang: str, ref: str, hyp: str) -> tuple[str, float]:
    return ("WER", wer(ref, hyp)) if lang == "en" else ("CER", cer(ref, hyp))


def keyword_hits(keywords: list[str], hyp: str) -> tuple[int, int]:
    n = lambda s: s.replace(" ", "").lower()
    return sum(n(k) in n(hyp) for k in keywords), len(keywords)


def pct(x, digits=1):
    return "-" if x is None else f"{x * 100:.{digits}f}%"


def ms(x):
    return "-" if x is None else f"{x:,.0f}ms"


def p50_p95(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    return float(np.percentile(values, 50)), float(np.percentile(values, 95))


def md_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


@contextmanager
def timer():
    box = {}
    t0 = time.perf_counter()
    yield box
    box["ms"] = (time.perf_counter() - t0) * 1000


# ---------------- OpenAI 클라이언트 ----------------
def make_client(dry_run: bool, truth: dict | None = None, seed: int = 7):
    """dry_run=True: API 없이 파이프라인을 검증하는 모의 클라이언트(결과 수치는 의미 없음)"""
    if not dry_run:
        from openai import OpenAI

        from backend.core.voice_config import settings
        if not settings.openai_api_key:
            raise SystemExit("OPENAI_API_KEY가 없습니다. .env를 확인하거나 --dry-run으로 실행하세요.")
        return OpenAI(api_key=settings.openai_api_key, timeout=60, max_retries=1)
    return MockOpenAI(truth or {}, seed)


class MockOpenAI:
    """정답 문장에 모델별로 약간의 잡음을 섞어 돌려주는 모의 클라이언트"""

    NOISE = {"gpt-transcribe": 0.02, "gpt-4o-transcribe": 0.03, "gpt-4o-mini-transcribe": 0.05, "whisper-1": 0.04}
    DELAY = {"gpt-transcribe": 0.012, "gpt-4o-transcribe": 0.015, "gpt-4o-mini-transcribe": 0.01, "whisper-1": 0.02,
             "tts-1": 0.004, "tts-1-hd": 0.009, "gpt-4o-mini-tts": 0.006}

    def __init__(self, truth: dict, seed: int):
        self.truth = truth
        self.rng = random.Random(seed)
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self._transcribe),
                                     speech=SimpleNamespace(create=self._speech,
                                                            with_streaming_response=SimpleNamespace(create=self._stream)))

    def _transcribe(self, model, file, **kw):
        time.sleep(self.DELAY.get(model, 0.01))
        name = file[0] if isinstance(file, tuple) else str(file)
        text = self.truth.get(Path(name).stem, "")
        chars = list(text)
        for i in range(len(chars)):
            if chars[i].isalnum() and self.rng.random() < self.NOISE.get(model, 0.03):
                chars[i] = "x"
        return SimpleNamespace(text="".join(chars))

    def _wav(self, text):
        import io
        import wave
        sr = 16000
        dur = max(0.8, 0.07 * len(text))
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        pcm = (0.2 * np.sin(2 * np.pi * 220 * t) * 32767).astype("<i2").tobytes()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr), w.writeframes(pcm)
        return buf.getvalue()

    def _speech(self, model, voice, input, **kw):
        time.sleep(self.DELAY.get(model, 0.005) * 3)
        return SimpleNamespace(content=self._wav(input))

    @contextmanager
    def _stream(self, model, voice, input, **kw):
        data = self._wav(input)
        delay = self.DELAY.get(model, 0.005)

        def iter_bytes(chunk_size=4096):
            time.sleep(delay)
            for i in range(0, len(data), chunk_size):
                yield data[i:i + chunk_size]
            time.sleep(delay)
        yield SimpleNamespace(iter_bytes=iter_bytes)


DEPRECATED = {"whisper-1", "gpt-4o-transcribe", "gpt-4o-mini-transcribe", "tts-1", "tts-1-hd", "gpt-4o-mini-tts"}


def pick_best(ranking: list[tuple[str, float]], tie: float = 1.0) -> tuple[str | None, str]:
    """1위를 고르되, 1·2위 차이가 tie점 미만이면 지원 종료 예정이 아닌 모델을 우선. (모델, 사유) 반환"""
    if not ranking:
        return None, ""
    best, bs = ranking[0]
    if len(ranking) > 1 and bs - ranking[1][1] < tie:
        alive = [m for m, sc in ranking if bs - sc < tie and m.split("+")[0] not in DEPRECATED]
        if alive and alive[0] != best:
            return alive[0], f"`{best}`와 {bs - dict(ranking)[alive[0]]:.1f}점 차이로 사실상 동률 → 지원 종료 예정이 아닌 `{alive[0]}` 선택"
        if best.split("+")[0] not in DEPRECATED:
            return best, f"2위와 {bs - ranking[1][1]:.1f}점 차이로 근소하지만, 1위가 지원이 계속되는 모델이라 그대로 선택"
        return best, "1·2위가 1점 미만 차이로 사실상 동률(둘 다 지원 종료 예정) → 점수 1위 유지"
    return best, "종합 점수 1위"
