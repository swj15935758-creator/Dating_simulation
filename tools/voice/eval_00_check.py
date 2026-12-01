"""[0단계] 평가 전 환경·녹음 파일 점검 → reports/00_환경점검.md
실행: python -m tools.voice.eval_00_check
- 가상환경·패키지·API 키·ffmpeg 확인
- samples/rec/ko, samples/rec/en 의 녹음 파일 목록(문장·녹음자·소음 여부), 이름 규칙 위반 파일
- 녹음자 성별 매핑 파일(data/recorders.json)이 없으면 틀을 만들어 줌 → 직접 male/female 기입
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
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime

from tools.voice.eval_common import AUDIO_EXT, LANGS, REPORTS, ROOT, load_cases, load_recorders, md_table, parse_recording


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="samples/rec")
    args = ap.parse_args()
    rec_dir = ROOT / args.dir
    lines, problems = [], []

    # 1) 환경
    from backend.services.voice.audio_check import analyze, find_ffmpeg
    from backend.core.voice_config import settings
    in_venv = sys.prefix != sys.base_prefix
    pkgs = {p: importlib.util.find_spec(p) is not None for p in ("openai", "numpy", "dotenv", "openpyxl", "imageio_ffmpeg")}
    env_rows = [
        ["파이썬", sys.version.split()[0], "✅"],
        ["가상환경(.venv) 사용", str(in_venv), "✅" if in_venv else "⚠️ .venv\\Scripts\\activate 후 실행 권장"],
        ["OPENAI_API_KEY", "설정됨" if settings.openai_api_key else "없음", "✅" if settings.openai_api_key else "❌ 실제 평가 불가(--dry-run만 가능)"],
        ["ffmpeg", find_ffmpeg() or "없음", "✅" if find_ffmpeg() else "❌ python -m pip install imageio-ffmpeg"],
        ["지원 언어", ", ".join(settings.supported_langs), "✅" if tuple(settings.supported_langs) == LANGS else "⚠️ config.py 확인"],
    ]
    for p, ok in pkgs.items():
        env_rows.append([f"패키지 {p}", "설치됨" if ok else "없음", "✅" if ok else f"❌ python -m pip install {p.replace('_', '-')}"])
    problems += [r[0] for r in env_rows if r[2].startswith("❌")]

    # 2) 녹음 파일
    cases = load_cases()
    files = sorted(f for f in rec_dir.rglob("*") if f.suffix.lower() in AUDIO_EXT) if rec_dir.exists() else []
    valid, bad, too_short = [], [], []
    for f in files:
        info = parse_recording(f)
        if not info or info["id"] not in cases:
            bad.append(f.relative_to(ROOT))
            continue
        if f.parent.name not in (info["lang"], rec_dir.name):
            bad.append(f"{f.relative_to(ROOT)} (폴더와 언어 불일치)")
            continue
        try:
            dur = analyze(f.read_bytes()).duration_sec
        except Exception as e:  # noqa: BLE001
            bad.append(f"{f.relative_to(ROOT)} (읽기 실패: {getattr(e, 'code', e)})")
            continue
        if dur < settings.min_audio_sec:
            too_short.append(f.name)
        valid.append({**info, "file": f, "sec": dur})

    by_lang_rec = defaultdict(lambda: Counter())
    for v in valid:
        by_lang_rec[v["lang"]][v["recorder"] + (" (소음)" if v["noise"] else "")] += 1
    recorders = sorted({v["recorder"] for v in valid})

    # 3) 녹음자 성별 매핑
    mapping = load_recorders()
    missing = [r for r in recorders if mapping.get(r) not in ("male", "female")]
    if missing:
        new = {**mapping, **{r: mapping.get(r, "unknown") for r in recorders}}
        (DATA / "recorders.json").write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
        problems.append(f"data/recorders.json 에 성별 기입 필요: {', '.join(missing)}")

    # 4) 커버리지(문장 × 언어 × 성별)
    cov_rows = []
    for lang in LANGS:
        for g in ("female", "male"):
            ids = sorted({v["id"] for v in valid if v["lang"] == lang and mapping.get(v["recorder"]) == g and not v["noise"]})
            cov_rows.append([lang, g, f"{len(ids)}/14", ", ".join(ids) if len(ids) < 14 else "전체"])

    # 5) 예상 API 호출 수
    n = len(valid)
    calls_stt = n * 5  # 모델 4개 + 키워드 힌트 변형 1개
    calls_tts = 16 * 3 * 2 * 2  # 문장 16 × 모델 3 × 목소리 2 × (생성 + 왕복 인식)

    lines.append(f"# 0단계: 평가 환경 점검\n\n- 점검 시각: {datetime.now():%Y-%m-%d %H:%M}\n- 녹음 폴더: `{args.dir}`\n")
    lines.append("## 1. 실행 환경\n\n" + md_table(["항목", "값", "판정"], env_rows))
    lines.append("\n## 2. 녹음 파일\n")
    lines.append(f"- 유효 {len(valid)}개 · 규칙 위반/읽기 실패 {len(bad)}개 · 너무 짧음 {len(too_short)}개")
    lines.append(f"- 평균 길이 {sum(v['sec'] for v in valid) / max(len(valid), 1):.1f}초\n")
    rows = [[lang, rec, cnt, mapping.get(rec.split(' ')[0], 'unknown')] for lang in LANGS for rec, cnt in sorted(by_lang_rec[lang].items())]
    lines.append(md_table(["언어", "녹음자", "파일 수", "성별"], rows) if rows else "녹음 파일이 없습니다.")
    if bad:
        lines.append("\n**규칙 위반 파일** (파일명: `S01_ko_이름.wav`, 소음은 `_noise`, 언어 폴더 일치)\n")
        lines += [f"- `{b}`" for b in bad]
    if too_short:
        lines.append("\n**너무 짧은 파일** (재녹음 권장): " + ", ".join(too_short))
    lines.append("\n## 3. 문장 커버리지 (조용한 환경)\n\n" + md_table(["언어", "성별", "녹음 문장", "목록"], cov_rows))
    lines.append(f"\n## 4. 예상 API 호출\n\n- STT 평가: 약 {calls_stt}회 (파일 {n}개 × 모델·변형 5개)\n"
                 f"- TTS 평가: 약 {calls_tts}회 (문장 16 × 모델 3 × 목소리 2 × 생성·왕복인식)\n"
                 "- 모두 짧은 오디오라 비용 부담은 작음. 실제 사용량은 OpenAI 대시보드 Usage에서 확인")
    lines.append("\n## 5. 판정\n")
    lines.append("✅ 다음 단계 진행 가능: `python -m tools.voice.eval_01_stt`" if not problems else
                 "❌ 아래를 해결한 뒤 다시 실행하세요\n\n" + "\n".join(f"- {p}" for p in problems))

    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / "00_환경점검.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\n→ {out.relative_to(ROOT)} 저장")


if __name__ == "__main__":
    main()
