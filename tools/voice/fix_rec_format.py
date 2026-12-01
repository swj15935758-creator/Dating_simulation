"""녹음 파일 형식 점검·변환 (STT 400 'format not supported' 대응)

사용:
    python -m tools.voice.fix_rec_format            # 점검만 (변경 없음)
    python -m tools.voice.fix_rec_format --fix      # 문제 파일을 16kHz/mono/16bit PCM WAV로 변환

원본은 samples/rec_backup/ 에 보관한 뒤 같은 이름으로 덮어씁니다.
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
import shutil
import struct
import subprocess
from pathlib import Path

from backend.services.voice.audio_check import _ffmpeg_env, find_ffmpeg

AUDIO_EXT = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".mp4", ".aac", ".3gp"}


def inspect(path: Path) -> tuple[bool, str]:
    """(정상 여부, 설명) — 정상 = RIFF/WAVE + PCM(1) + 16bit"""
    head = path.read_bytes()[:4096]
    if len(head) < 12:
        return False, "파일이 비어 있거나 너무 작음"
    if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
        sig = head[:12]
        if sig[4:8] == b"ftyp":
            kind = "m4a/mp4"
        elif sig[:3] == b"ID3" or sig[:2] in (b"\xff\xfb", b"\xff\xf3"):
            kind = "mp3"
        elif sig[:4] == b"\x1aE\xdf\xa3":
            kind = "webm"
        elif sig[:4] == b"OggS":
            kind = "ogg"
        else:
            kind = f"알 수 없음({sig[:8]!r})"
        return False, f"확장자는 .wav지만 실제 형식은 {kind}"
    i = 12
    while i + 8 <= len(head):
        cid, size = head[i:i + 4], struct.unpack("<I", head[i + 4:i + 8])[0]
        if cid == b"fmt ":
            fmt, ch, sr = struct.unpack("<HHI", head[i + 8:i + 16])
            bits = struct.unpack("<H", head[i + 22:i + 24])[0]
            desc = f"WAV fmt={fmt} ch={ch} sr={sr} bits={bits}"
            if fmt == 0xFFFE:
                return False, desc + " (WAVE_EXTENSIBLE)"
            if fmt != 1:
                return False, desc + (" (32bit float)" if fmt == 3 else " (PCM 아님)")
            if bits != 16:
                return False, desc + " (16bit 아님)"
            return True, desc
        i += 8 + size + (size & 1)
    return False, "WAV fmt 청크 없음"


def convert(src: Path, ffmpeg: str, base: Path) -> None:
    rel = src.relative_to(base)
    backup = SAMPLES / "rec_backup" / rel
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        shutil.copy2(src, backup)
    dst = src.with_suffix(".wav")
    tmp = dst.with_name(dst.stem + "__tmp.wav")
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(backup),
         "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", "-c:a", "pcm_s16le", str(tmp)],
        check=True, env=_ffmpeg_env(),
    )
    tmp.replace(dst)
    if src != dst and src.exists():
        src.unlink()  # 원본은 rec_backup 에 있음


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="samples/rec")
    ap.add_argument("--fix", action="store_true", help="문제 파일 변환")
    args = ap.parse_args()

    files = [p for p in sorted((ROOT / args.dir).rglob("*")) if p.suffix.lower() in AUDIO_EXT]
    bad = []
    for p in files:
        ok, why = inspect(p) if p.suffix.lower() == ".wav" else (False, f"{p.suffix} 파일")
        mark = "OK " if ok else "BAD"
        print(f"[{mark}] {p.relative_to(ROOT)}  {why}")
        if not ok:
            bad.append(p)

    print(f"\n총 {len(files)}개 · 정상 {len(files) - len(bad)}개 · 문제 {len(bad)}개")
    if not bad:
        return
    if not args.fix:
        print("→ 변환하려면:  python -m tools.voice.fix_rec_format --fix")
        return
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise SystemExit("ffmpeg를 찾을 수 없습니다 (python -m pip install imageio-ffmpeg)")
    for p in bad:
        convert(p, ffmpeg, ROOT / args.dir)
        print(f"변환 완료: {p.relative_to(ROOT)}")
    print("\n원본 보관: samples/rec_backup/  → 이제 eval_01을 다시 실행하세요.")


if __name__ == "__main__":
    main()
