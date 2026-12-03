"""STT 호출 전 입력 음성 사전 검사(D02-5). API 비용을 쓰기 전에 무음·길이 오류를 걸러낸다."""
from __future__ import annotations

import io
import shutil
import subprocess
import wave
from dataclasses import dataclass

import numpy as np

from backend.core.config.voice_config import VoiceSettings, settings as default_settings
from backend.core.config.voice_errors import VoiceMediaError

SAMPLE_RATE = 16000


@dataclass
class AudioStats:
    duration_sec: float
    rms: float
    peak: float


def _decode_wav(data: bytes) -> tuple[np.ndarray, int]:
    """16비트 PCM wav는 표준 라이브러리로 빠르게, 그 외(8/24/32비트·float·헤더 손상)는 ffmpeg로."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return _decode_ffmpeg(data)
    if width != 2:
        return _decode_ffmpeg(data)
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1)
    return pcm, sr


def _ffmpeg_env() -> dict:
    """ffmpeg 실행용 최소 환경변수. Windows는 환경변수 하나가 32,767자를 넘으면
    subprocess가 ValueError를 내므로(PATH 중복 누적이 흔한 원인) 필요한 것만 넘긴다."""
    import os
    path = os.pathsep.join(dict.fromkeys(p for p in os.environ.get("PATH", "").split(os.pathsep) if p))
    env = {"PATH": path[:30000]}
    for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "LANG"):
        if k in os.environ and len(os.environ[k]) < 30000:
            env[k] = os.environ[k]
    return env


def find_ffmpeg() -> str | None:
    """1) PATH의 ffmpeg  2) pip 패키지 imageio-ffmpeg에 내장된 ffmpeg (관리자 권한·PATH 설정 불필요)"""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - 미설치·바이너리 없음
        return None


def _decode_ffmpeg(data: bytes) -> tuple[np.ndarray, int]:
    exe = find_ffmpeg()
    if not exe:
        raise VoiceMediaError("V005_BAD_FORMAT", "ffmpeg 없음: wav만 지원 (pip install imageio-ffmpeg)")
    proc = subprocess.run(
        [exe, "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
         "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "pipe:1"],
        input=data, capture_output=True, timeout=20, env=_ffmpeg_env(),
    )
    if proc.returncode != 0:
        raise VoiceMediaError("V005_BAD_FORMAT", proc.stderr.decode(errors="ignore")[:200])
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0, SAMPLE_RATE


def analyze(data: bytes) -> AudioStats:
    if not data:
        raise VoiceMediaError("V001_EMPTY_AUDIO")
    pcm, sr = _decode_wav(data) if data[:4] == b"RIFF" else _decode_ffmpeg(data)
    if pcm.size == 0:
        raise VoiceMediaError("V001_EMPTY_AUDIO")
    return AudioStats(pcm.size / sr, float(np.sqrt(np.mean(pcm ** 2))), float(np.max(np.abs(pcm))))


def validate(data: bytes, cfg: VoiceSettings = default_settings) -> AudioStats:
    stats = analyze(data)
    if stats.duration_sec < cfg.min_audio_sec:
        raise VoiceMediaError("V002_TOO_SHORT", f"{stats.duration_sec:.2f}s")
    if stats.duration_sec > cfg.max_audio_sec:
        raise VoiceMediaError("V003_TOO_LONG", f"{stats.duration_sec:.1f}s")
    if stats.rms < cfg.silence_rms:
        raise VoiceMediaError("V004_SILENCE", f"rms={stats.rms:.4f}")
    return stats


def onset_report(data: bytes, head_sec: float = 3.0) -> dict:
    """녹음 앞부분 진단: 실제 목소리가 시작된 시점과, 앞 3초가 뒷부분보다 얼마나 작은지(dB).
    앞부분이 크게 작으면(-10dB 이하) 브라우저 에코 제거·자동 음량 조절이 배경음 때문에 첫마디를 눌러버린 것"""
    pcm, sr = _decode_wav(data) if data[:4] == b"RIFF" else _decode_ffmpeg(data)
    win = max(int(sr * 0.05), 1)
    n = len(pcm) // win
    if n == 0:
        return {"duration_sec": 0.0, "speech_start_sec": None, "head_vs_rest_db": None}
    rms = np.sqrt(np.mean(pcm[: n * win].reshape(n, win) ** 2, axis=1)) + 1e-9
    thr = max(np.percentile(rms, 90) * 0.15, 0.003)
    voiced = np.nonzero(rms > thr)[0]
    h = int(head_sec / 0.05)
    head, rest = rms[:h], rms[h:]
    diff = None
    if len(rest) >= 4 and len(head):
        diff = round(float(20 * np.log10(np.percentile(head, 90) / np.percentile(rest, 90))), 1)
    return {"duration_sec": round(len(pcm) / sr, 2),
            "speech_start_sec": round(float(voiced[0] * 0.05), 2) if len(voiced) else None,
            "head_vs_rest_db": diff}


def prepare_for_stt(data: bytes, lead_ms: int = 400, tail_sec: float = 0.3) -> bytes:
    """STT 보내기 전 다듬기 → 16kHz 모노 wav
    1) 동적 음량 보정(dynaudnorm): 에코 제거·자동 음량 때문에 작게 녹음된 첫 몇 초를 뒷부분 크기로 끌어올림
    2) 앞 0.4초·뒤 0.3초 무음 추가: 녹음 시작과 동시에 말한 첫 단어를 STT가 놓치지 않게 함
    실패하면 원본 그대로 반환"""
    exe = find_ffmpeg()
    if not exe or not data:
        return data
    fl = (f"aresample={SAMPLE_RATE},dynaudnorm=f=150:g=15:p=0.9:m=12,"
          f"adelay={lead_ms}:all=1,apad=pad_dur={tail_sec}")
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-af", fl,
             "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"],
            input=data, capture_output=True, timeout=20, env=_ffmpeg_env(),
        )
        return proc.stdout if proc.returncode == 0 and len(proc.stdout) > 1000 else data
    except Exception:  # noqa: BLE001
        return data


# ==========================================
# STT 입력 음성 볼륨 정규화
# ==========================================
def normalize_audio(data: bytes) -> bytes:

    # 기존 음성 디코딩 함수 재사용
    pcm, sr = (
        _decode_wav(data)
        if data[:4] == b"RIFF"
        else _decode_ffmpeg(data)
    )

    if pcm.size == 0:
        raise VoiceMediaError("V001_EMPTY_AUDIO")

    # 현재 음성 크기 계산
    rms = float(np.sqrt(np.mean(pcm ** 2)))
    peak = float(np.max(np.abs(pcm)))

    # 무음은 증폭하지 않음
    if rms < 1e-8 or peak < 1e-8:
        raise VoiceMediaError("V004_SILENCE")

    # 목표 음량 및 최대 증폭 배율
    target_rms = 0.08
    max_gain = 4.0

    # 과도한 증폭 및 음성 왜곡 방지
    gain = min(
        max(1.0, target_rms / rms),
        max_gain,
        0.95 / peak
    )

    # 음량 보정
    normalized = np.clip(pcm * gain, -0.95, 0.95)

    # 16비트 PCM 변환
    pcm16 = (normalized * 32767).astype("<i2")

    # WAV 형식으로 변환
    buffer = io.BytesIO()

    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm16.tobytes())

    print("\n===== STT 음성 정규화 =====")
    print(f"기존 RMS: {rms:.6f}")
    print(f"기존 Peak: {peak:.6f}")
    print(f"증폭 배율: {gain:.2f}배")
    print(f"보정 RMS: {np.sqrt(np.mean(normalized ** 2)):.6f}")
    print("==========================")

    return buffer.getvalue()
