"""배경음(BGM) 합성: 캐릭터 대사 음성 아래에 에피소드 배경음을 작게 깔아 하나의 mp3로 만든다.

- 배경음 파일: src/frontend/assets/bgm/ep{1|2|3}.mp3
- 배경음이 먼저 깔리고(1.2초) 대사가 시작, 대사 뒤 2초 여운 후 페이드아웃
- 배경음 파일이 없으면 대사만 mp3로 저장 (게임 진행은 계속)
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from backend.core.config.voice_paths import ASSETS
from backend.services.voice.audio_check import _ffmpeg_env, find_ffmpeg

BGM_VOLUME = 0.25      # 대사 아래로 깔리는 배경음 크기 (0.2~0.3 권장)
VOICE_DELAY_MS = 1200  # 배경음이 먼저 깔리고 대사 시작
TAIL_SEC = 2.0         # 대사 뒤 배경음 여운
FADE_SEC = 1.5


def bgm_path(episode: int) -> Path | None:
    """에피소드 번호 → 배경음 파일 (없으면 None)"""
    p = ASSETS / "bgm" / f"ep{int(episode)}.mp3"
    return p if p.exists() else None


def _ffmpeg() -> str:
    ff = find_ffmpeg()
    if not ff:
        raise RuntimeError("ffmpeg 없음: python -m pip install imageio-ffmpeg")
    return ff


def duration(path: Path) -> float:
    """ffmpeg 출력에서 길이(초) 읽기"""
    p = subprocess.run([_ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", env=_ffmpeg_env())
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def mix_with_bgm(voice: Path, episode: int, out: Path, bgm: Path | None = None) -> Path:
    """대사 음성 + 에피소드 배경음 → mp3. 배경음이 없으면 대사만 mp3로 저장"""
    out.parent.mkdir(parents=True, exist_ok=True)
    bgm = bgm or bgm_path(episode)
    total = VOICE_DELAY_MS / 1000 + duration(voice) + TAIL_SEC
    if bgm is None:
        cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-i", str(voice), "-c:a", "libmp3lame", "-q:a", "3", str(out)]
    else:
        d = VOICE_DELAY_MS
        fl = (f"[0:a]atrim=0:{total:.2f},volume={BGM_VOLUME},afade=t=in:d=0.8,"
              f"afade=t=out:st={max(total - FADE_SEC, 0):.2f}:d={FADE_SEC}[b];"
              f"[1:a]adelay={d}|{d},apad[v];"
              f"[b][v]amix=inputs=2:duration=first:normalize=0[m]")
        cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(bgm), "-i", str(voice),
               "-filter_complex", fl, "-map", "[m]", "-t", f"{total:.2f}", "-c:a", "libmp3lame", "-q:a", "3", str(out)]
    subprocess.run(cmd, check=True, env=_ffmpeg_env())
    return out
