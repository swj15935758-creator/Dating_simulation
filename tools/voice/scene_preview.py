"""캐릭터 장면 미리보기: 이미지 + 대사 음성 + 에피소드 배경음

파일 규칙
    이미지   assets/assets/characters/**/Type{A|B}_{F|M}_E{1|2|3}.png
             TypeA=안정형, TypeB=즉흥형, F=여, M=남, E1=카페(첫 만남), E2=청계천 산책, E3=펍
    대사     LINES (tools/voice/gen_type_a_voice.py · gen_type_b_voice.py와 같은 인사말)
    목소리   assets/characters/{A_F..}/greeting_ko.mp3 (확정본) → 없으면 voice_candidates/greeting_<목소리>.mp3
             → 둘 다 없으면 TTS로 생성(OPENAI_API_KEY 필요)
    배경음   assets/BGM/EP{1|2|3}.mp3

사용
    python -m tools.voice.scene_preview                      # 12장면 mp3 생성 → samples/scene_preview/
    python -m tools.voice.scene_preview --video              # 이미지+소리 mp4도 생성
    python -m tools.voice.scene_preview --only TypeA_F_E1 --play
    python -m tools.voice.scene_preview --voice A_F=marin B_M=verse
    streamlit run tools/voice/scene_viewer.py                # 화면에서 고르고 듣기
"""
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


import argparse
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


TYPES = {"A": "안정형", "B": "즉흥형"}
GENDERS = {"F": "여", "M": "남"}
EPISODES = {1: "카페 (첫 만남)", 2: "청계천 산책", 3: "펍"}
# characters.json 기준 이름 (B_F 윤하린 = 여, B_M 윤도현 = 남)
NAMES = {"A_F": "한서윤", "A_M": "한서준", "B_F": "윤하린", "B_M": "윤도현"}
LINES = {
    "A_F": "안녕하세요. 저는 한서윤 입니다.",
    "A_M": "안녕하세요. 저는 한서준 입니다.",
    "B_F": "안녕하세요. 저는 윤하린입니다.",
    "B_M": "안녕하세요. 저는 윤도현입니다.",
}
# 투표 전 기본 목소리 (characters.json의 openai_voice). --voice 로 바꿀 수 있음
DEFAULT_VOICE = {"A_F": "marin", "A_M": "cedar", "B_F": "shimmer_sweet_p2", "B_M": "verse"}

BGM_VOLUME = 0.25      # 대사 아래로 깔리는 배경음 크기 (설계서 duck_to 0.2~0.3)
VOICE_DELAY_MS = 1200  # 배경음이 먼저 깔리고 대사 시작
TAIL_SEC = 2.0         # 대사 뒤 배경음 여운
FADE_SEC = 1.5

NAME_RE = re.compile(r"^Type([AB])_([FM])_E([123])$", re.I)


@dataclass
class Scene:
    key: str            # TypeA_F_E1
    variant: str        # A_F
    episode: int        # 1
    image: Path
    bgm: Path | None

    @property
    def title(self) -> str:
        t, g = self.variant.split("_")
        return f"{NAMES[self.variant]} · {TYPES[t]} {GENDERS[g]} · EP{self.episode} {EPISODES[self.episode]}"

    @property
    def line(self) -> str:
        return LINES[self.variant]


def find_scenes(root: Path = ROOT) -> list[Scene]:
    """이미지 이름으로 장면 12개를 찾음. 같은 이름이 여러 폴더에 있으면 하나만 사용"""
    img_root = root / "assets" / "assets" / "characters"
    seen: dict[str, Scene] = {}
    for p in sorted(img_root.rglob("*.png")):
        m = NAME_RE.match(p.stem)
        if not m or p.stem in seen:
            continue
        t, g, e = m.group(1).upper(), m.group(2).upper(), int(m.group(3))
        key = f"Type{t}_{g}_E{e}"
        bgm = root / "assets" / "BGM" / f"EP{e}.mp3"
        seen[key] = Scene(key, f"{t}_{g}", e, p, bgm if bgm.exists() else None)
    return [seen[k] for k in sorted(seen)]


def voice_options(variant: str, root: Path = ROOT) -> dict[str, Path]:
    """{'확정본' or 목소리 이름: 파일}"""
    base = root / "assets" / "characters" / variant
    out: dict[str, Path] = {}
    if (base / "greeting_ko.mp3").exists():
        out["확정본"] = base / "greeting_ko.mp3"
    for f in sorted((base / "voice_candidates").glob("greeting_*.mp3")):
        out[f.stem.removeprefix("greeting_")] = f
    return out


def voice_file(variant: str, voice: str | None = None, root: Path = ROOT) -> Path:
    opts = voice_options(variant, root)
    if voice and voice in opts:
        return opts[voice]
    if not voice and "확정본" in opts:
        return opts["확정본"]
    want = voice or DEFAULT_VOICE[variant]
    if want in opts:
        return opts[want]
    return _synthesize(variant, want, root)


def _synthesize(variant: str, voice: str, root: Path) -> Path:
    """후보 파일이 없을 때만 TTS 호출"""
    from openai import OpenAI

    from backend.core.voice_config import settings
    if settings.use_mock:
        raise SystemExit(f"{variant}의 '{voice}' 음성 파일이 없고 OPENAI_API_KEY도 없습니다. "
                         f"먼저 gen_type_a_voice / gen_type_b_voice를 실행하세요.")
    out = root / "assets" / "characters" / variant / "voice_candidates" / f"greeting_{voice}.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = OpenAI(api_key=settings.openai_api_key).audio.speech.create(
        model=settings.tts_model, voice=voice, input=LINES[variant], response_format="mp3")
    out.write_bytes(r.content)
    return out


def _ffmpeg() -> str:
    from backend.services.voice.audio_check import find_ffmpeg
    ff = find_ffmpeg()
    if not ff:
        raise SystemExit("ffmpeg 없음: python -m pip install imageio-ffmpeg")
    return ff


def _env() -> dict:
    from backend.services.voice.audio_check import _ffmpeg_env
    return _ffmpeg_env()


def _duration(path: Path) -> float:
    """ffmpeg 출력에서 길이(초) 읽기"""
    p = subprocess.run([_ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", env=_env())
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def mix(scene: Scene, voice: Path, out: Path) -> Path:
    """배경음(작게) 위에 대사를 얹어 mp3로 저장. 배경음이 없으면 대사만"""
    out.parent.mkdir(parents=True, exist_ok=True)
    total = VOICE_DELAY_MS / 1000 + _duration(voice) + TAIL_SEC
    if scene.bgm is None:
        cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-i", str(voice), "-c:a", "libmp3lame", "-q:a", "3", str(out)]
    else:
        d = VOICE_DELAY_MS
        fl = (f"[0:a]atrim=0:{total:.2f},volume={BGM_VOLUME},afade=t=in:d=0.8,"
              f"afade=t=out:st={max(total - FADE_SEC, 0):.2f}:d={FADE_SEC}[b];"
              f"[1:a]adelay={d}|{d},apad[v];"
              f"[b][v]amix=inputs=2:duration=first:normalize=0[m]")
        cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(scene.bgm), "-i", str(voice),
               "-filter_complex", fl, "-map", "[m]", "-t", f"{total:.2f}", "-c:a", "libmp3lame", "-q:a", "3", str(out)]
    subprocess.run(cmd, check=True, env=_env())
    return out


def video(scene: Scene, audio: Path, out: Path) -> Path:
    """정지 이미지 + 혼합 음성 → mp4 (팀 공유·검수용)"""
    cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-loop", "1", "-i", str(scene.image), "-i", str(audio),
           "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
           "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)]
    subprocess.run(cmd, check=True, env=_env())
    return out


def build(scene: Scene, voice: str | None = None, with_video: bool = False, root: Path = ROOT) -> dict:
    vf = voice_file(scene.variant, voice, root)
    out_dir = root / "samples" / "scene_preview"
    mp3 = mix(scene, vf, out_dir / f"{scene.key}.mp3")
    res = {"scene": scene, "voice_file": vf, "mp3": mp3}
    if with_video:
        res["mp4"] = video(scene, mp3, out_dir / f"{scene.key}.mp4")
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="이미지 + 대사 + 배경음 장면 미리보기")
    ap.add_argument("--only", nargs="+", help="예: TypeA_F_E1 TypeB_M_E3")
    ap.add_argument("--voice", nargs="+", metavar="VID=VOICE", help="예: A_F=marin B_M=verse")
    ap.add_argument("--video", action="store_true", help="mp4도 생성")
    ap.add_argument("--play", action="store_true", help="생성 후 바로 재생(Windows)")
    a = ap.parse_args()

    picks = dict(v.split("=", 1) for v in (a.voice or []))
    scenes = find_scenes()
    if a.only:
        scenes = [s for s in scenes if s.key.lower() in {k.lower() for k in a.only}]
    if not scenes:
        raise SystemExit("장면 이미지를 찾지 못했습니다: assets/assets/characters/**/TypeA_F_E1.png 형식인지 확인")
    for s in scenes:
        r = build(s, picks.get(s.variant), a.video)
        bgm = s.bgm.name if s.bgm else "배경음 없음"
        print(f"{s.key:12} {s.title:32} 목소리={r['voice_file'].stem.removeprefix('greeting_'):8} "
              f"배경음={bgm} → {r['mp3'].relative_to(ROOT)}")
        if a.play and os.name == "nt":
            os.startfile(r.get("mp4", r["mp3"]))  # noqa: S606
    missing = {f"Type{t}_{g}_E{e}" for t in TYPES for g in GENDERS for e in EPISODES} - {s.key for s in find_scenes()}
    if missing and not a.only:
        print("이미지 없음:", ", ".join(sorted(missing)))


if __name__ == "__main__":
    main()
