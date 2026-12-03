"""타입캐스트로 캐릭터 목소리를 더 사람답게 — 준비·비교 도구

순서 (저장소 최상위에서, .venv 켠 상태):
  1) python -m tools.voice.typecast_tools samples          # 현재 확정 목소리(OpenAI)로 캐릭터별 복제용 샘플(약 25초) 생성
  2) python -m tools.voice.typecast_tools clone            # 샘플을 타입캐스트에 올려 목소리 복제 → characters.json 에 voice_id 저장
  3) python -m tools.voice.typecast_tools compare          # 같은 대사를 OpenAI / 타입캐스트(감정 프리셋) / 타입캐스트(문맥 감정)로 비교
  4) .env 에 TTS_PROVIDER=typecast  → 게임 목소리가 타입캐스트로 바뀜 (실패하면 자동으로 OpenAI)

복제가 막힐 때(무료 플랜 슬롯 없음 등) — 타입캐스트 기본 캐릭터 목소리로 대신:
  python -m tools.voice.typecast_tools voices --gender female     # 목소리 목록·미리듣기 주소
  python -m tools.voice.typecast_tools set --vid B_F --voice tc_xxxxxxxx

옵션: --only A_F B_M (일부 캐릭터만)
필요: .env 에 OPENAI_API_KEY(1단계), TYPECAST_API_KEY(2~3단계)
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_HERE = _Path(__file__).resolve()
_ROOT = next(p for p in _HERE.parents if (p / "src" / "backend").is_dir())
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)

import argparse  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402

import numpy as np  # noqa: E402

from backend.core.config.voice_config import settings  # noqa: E402
from backend.services.voice.characters import variants  # noqa: E402

OUT = _ROOT / "samples" / "typecast"   # git 제외 폴더
SR = 24000

# 복제용 샘플: 여러 감정을 섞어야 복제 목소리도 감정 폭이 넓어짐 (약 25초)
SAMPLE_LINES = [
    "안녕하세요! 오늘 날씨 진짜 좋지 않아요?",
    "아, 그 영화 저도 봤어요. 마지막 장면에서 완전 울었잖아요.",
    "음… 사실 조금 긴장했는데, 얘기하다 보니까 편해졌어요.",
    "에이, 설마요. 농담이죠? 하하.",
    "그랬구나. 많이 힘들었겠다. 얘기해 줘서 고마워요.",
    "우와, 진짜요? 대박이다!",
    "다음에 또 같이 오면 좋겠어요. 그때는 제가 커피 살게요.",
    "그럼 오늘은 여기까지 할까요? 조심히 들어가요.",
]

# 비교용: (바로 앞 사용자 발화, 캐릭터 대사)
COMPARE_LINES = [
    ("영화 재밌었어요?", "네! 진짜 재밌었어요. 특히 마지막 반전이요, 완전 소름 돋았잖아요."),
    ("저 사실 오늘 좀 늦을 뻔했어요.", "에이, 괜찮아요. 저도 방금 왔어요. 근데… 뛰어온 거예요? 하하."),
    ("요즘 회사 일이 너무 힘들어요.", "아… 그랬구나. 많이 지쳤겠다. 오늘은 그냥 편하게 쉬어요."),
    ("저 이 노래 진짜 좋아해요.", "헐, 진짜요? 저도요! 우리 취향 완전 똑같네요."),
    ("오늘 즐거웠어요.", "저도요. 오늘 정말 고마웠어요. 다음에 또 봐요."),
]


def _ffmpeg() -> str:
    from backend.services.voice.audio_check import find_ffmpeg
    ff = find_ffmpeg()
    if not ff:
        raise SystemExit("ffmpeg 없음: python -m pip install imageio-ffmpeg")
    return ff


def _env():
    from backend.services.voice.audio_check import _ffmpeg_env
    return _ffmpeg_env()


def _to_pcm(audio: bytes) -> np.ndarray:
    p = subprocess.run([_ffmpeg(), "-loglevel", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                       input=audio, capture_output=True, check=True, env=_env())
    return np.frombuffer(p.stdout, dtype=np.int16)


def _to_mp3(pcm: np.ndarray, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([_ffmpeg(), "-loglevel", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(SR), "-i", "pipe:0",
                    "-c:a", "libmp3lame", "-q:a", "2", str(out)], input=pcm.tobytes(), check=True, env=_env())
    return out


def _targets(only):
    vs = variants()
    return {k: v for k, v in vs.items() if not only or k in only}


def _engine():
    from backend.integrations.voice.tts import TTSEngine
    return TTSEngine()


def cmd_samples(a):
    eng = _engine()
    if eng.cfg.use_mock or not eng.cfg.openai_api_key:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    gap = np.zeros(int(SR * 0.45), dtype=np.int16)
    for vid, v in _targets(a.only).items():
        parts = []
        for line in SAMPLE_LINES:
            r = eng.synthesize(line, vid, "ko", affinity=50, provider="openai")
            if not r.ok:
                print(f"{vid} 실패: {r.error_code} ({line})")
                continue
            parts += [_to_pcm(r.audio), gap]
        if not parts:
            continue
        pcm = np.concatenate(parts)
        sec = len(pcm) / SR
        out = _to_mp3(pcm, OUT / f"{vid}_sample.mp3")
        ok = "OK" if 5 <= sec <= 150 else "⚠ 5~150초 범위 밖"
        print(f"{vid} {v.name}: {out.relative_to(_ROOT)} ({sec:.1f}초) {ok}")
    print("\n다음 단계: python -m tools.voice.typecast_tools clone")


def _save_voice_id(vid: str, voice_id: str, note: str) -> None:
    p = settings.data_dir / "characters.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for t in d["types"]:
        for v in t["variants"]:
            if v["variant_id"] == vid:
                v["typecast_voice_id"] = voice_id
                v["typecast_note"] = note
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _client():
    from backend.integrations.voice.typecast import TypecastClient
    c = TypecastClient()
    if not c.enabled:
        raise SystemExit("TYPECAST_API_KEY가 없습니다. src/.env 에 TYPECAST_API_KEY=... 를 추가하세요.")
    return c


def cmd_clone(a):
    from backend.integrations.voice.typecast import TypecastError
    c = _client()
    for vid, v in _targets(a.only).items():
        sample = OUT / f"{vid}_sample.mp3"
        if not sample.exists():
            print(f"{vid}: 샘플 없음 → 먼저 samples 실행")
            continue
        try:
            res = c.clone(sample, f"heartline_{vid}")
        except TypecastError as e:
            print(f"{vid} 복제 실패: {e}")
            if e.status == 403:
                print("  → 복제 슬롯이 없는 요금제일 수 있습니다. 'voices' 로 기본 캐릭터를 골라 'set' 으로 지정하세요.")
                break
            continue
        voice_id = res.get("voice_id", "")
        _save_voice_id(vid, voice_id, f"퀵클로닝({settings.typecast_model}) ← 확정 OpenAI 목소리 샘플, 상태 {res.get('status')}")
        print(f"{vid} {v.name}: {voice_id} ({res.get('status')}) → characters.json 저장")
    print("\n다음 단계: python -m tools.voice.typecast_tools compare")


def cmd_compare(a):
    eng = _engine()
    out = OUT / "compare"
    for vid, v in _targets(a.only).items():
        if not v.typecast_voice_id:
            print(f"{vid}: typecast_voice_id 없음 → clone 또는 set 먼저")
            continue
        for i, (user, line) in enumerate(COMPARE_LINES, 1):
            runs = [("1_openai", dict(provider="openai")),
                    ("2_typecast_preset", dict(provider="typecast")),
                    ("3_typecast_smart", dict(provider="typecast", previous_text=user))]
            for tag, kw in runs:
                r = eng.synthesize(line, vid, "ko", affinity=55, cache=False, **kw)
                if not r.ok:
                    print(f"{vid} #{i} {tag} 실패: {r.error_code}")
                    continue
                if tag != "1_openai" and r.provider != "typecast":
                    print(f"{vid} #{i} {tag}: 타입캐스트 실패 → OpenAI로 대체됨 (서버 로그 확인)")
                    continue
                ext = "wav" if r.mime == "audio/wav" else "mp3"
                f = out / f"{vid}_{i}_{tag}.{ext}"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(r.audio)
        print(f"{vid} {v.name}: {out.relative_to(_ROOT)}/{vid}_*.mp3")
    print("\n파일 이름: 1_openai(현재) / 2_typecast_preset(감정 프리셋) / 3_typecast_smart(앞 대사 문맥으로 감정 추론)")


def cmd_voices(a):
    c = _client()
    rows = c.voices(gender=a.gender, voice_type="original")
    for v in rows:
        name = (v.get("voice_name") or {}).get("kor") or (v.get("voice_name") or {}).get("eng")
        emos = next((m.get("emotions") for m in v.get("models", []) if m.get("version") == settings.typecast_model), [])
        uses = ",".join(v.get("use_cases") or [])
        if a.use and a.use.lower() not in uses.lower():
            continue
        print(f"{v['voice_id']}  {name:<10} {v.get('gender') or '-':<6} {v.get('age') or '-':<12} 감정:{'/'.join(emos)}  [{uses}]  {v.get('preview_url') or ''}")


def cmd_set(a):
    if a.vid not in variants():
        raise SystemExit(f"알 수 없는 캐릭터: {a.vid} (A_F, A_M, B_F, B_M)")
    _save_voice_id(a.vid, a.voice, "타입캐스트 기본 캐릭터 목소리(직접 지정)")
    print(f"{a.vid} → {a.voice} 저장 (characters.json)")


def main() -> None:
    ap = argparse.ArgumentParser(description="타입캐스트 목소리 준비·비교")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("samples", cmd_samples), ("clone", cmd_clone), ("compare", cmd_compare)):
        p = sub.add_parser(name)
        p.add_argument("--only", nargs="+", choices=["A_F", "A_M", "B_F", "B_M"])
        p.set_defaults(fn=fn)
    p = sub.add_parser("voices")
    p.add_argument("--gender", choices=["male", "female"])
    p.add_argument("--use", help="용도 키워드로 거르기 (예: Game, Anime, Conversational)")
    p.set_defaults(fn=cmd_voices)
    p = sub.add_parser("set")
    p.add_argument("--vid", required=True)
    p.add_argument("--voice", required=True, help="tc_... 또는 uc_...")
    p.set_defaults(fn=cmd_set)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
