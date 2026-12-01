"""음성·미디어 운영 CLI.

python -m tools.voice.voice_tools checklist                 # 자산 준비 현황(D04-5)
python -m tools.voice.voice_tools gen-intro                 # 4 variant 자기소개 ko 음성 사전 생성(TTS)
python -m tools.voice.voice_tools dub-intro --lang en       # ko 소개 음성/영상 → Perso 더빙(사전 제작)
python -m tools.voice.voice_tools perso-estimate           # 더빙 크레딧 예산(키 불필요)
python -m tools.voice.voice_tools perso-plan               # Perso 남은 크레딧 조회
python -m tools.voice.voice_tools eval-stt --dir samples/rec/  # 4개 언어 녹음 CER/WER·키워드·지연(D08, D12)
python -m tools.voice.voice_tools precheck --dir samples/      # 사전검사만(키 불필요, D02 기준값 실측)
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
import json
import re
import time
from pathlib import Path

from backend.services.voice import media

from backend.services.voice.characters import variants
from backend.core.voice_config import settings
from backend.integrations.voice.perso import JobStore, PersoClient, dub_once
from backend.integrations.voice.stt import STTEngine
from backend.integrations.voice.tts import TTSEngine


def cer(ref: str, hyp: str) -> float:
    """문자 오류율(공백·문장부호 제거). 한국어 STT 품질 지표."""
    norm = lambda s: "".join(c for c in s if c.isalnum())
    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i, rc in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hc in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rc != hc))
    return d[-1] / max(len(r), 1)


def cmd_checklist(_):
    rows = media.asset_checklist()
    ready = sum(r["exists"] for r in rows)
    print(f"자산 {ready}/{len(rows)} 준비")
    for r in rows:
        print(("✅" if r["exists"] else "⬜"), r["category"], r["path"])


def cmd_gen_intro(_):
    tts = TTSEngine()
    for vid, v in variants().items():
        r = tts.synthesize(v.self_intro_ko, vid, "ko")
        ext = "wav" if r.mime == "audio/wav" else "mp3"
        out = settings.assets_dir / f"assets/intro/{vid}/intro_ko.{ext}"
        out.parent.mkdir(parents=True, exist_ok=True)
        if r.ok:
            out.write_bytes(r.audio)
        print(vid, v.name, "OK" if r.ok else r.error_code, out)


def cmd_dub_intro(a):
    client, store = PersoClient(), JobStore(settings.data_dir / "perso_jobs.json")
    for vid in variants():
        for kind, ext in (("video", "mp4"), ("audio", "mp3")):
            src = settings.assets_dir / f"assets/intro/{vid}/intro_ko.{ext}"
            if src.exists():
                job = dub_once(client, store, src, a.lang, kind, a.retry_failed)
                saved = ""
                if job.download_url:  # 결과를 intro_<lang>.mp3(또는 mp4)로 저장
                    import httpx
                    dst = src.with_name(f"intro_{a.lang}.{ext}")
                    with httpx.Client(timeout=120, follow_redirects=True) as h:
                        r = h.get(job.download_url)
                        r.raise_for_status()
                        dst.write_bytes(r.content)
                    saved = f" → {dst.relative_to(ROOT)}"
                print(vid, kind, job.status, (job.failure_reason or "") + saved)
                break
        else:
            print(vid, "원본 없음 → gen-intro 먼저 실행")


def wer(ref: str, hyp: str) -> float:
    """단어 오류율(영어용). 소문자·문장부호 제거 후 단어 단위 편집거리."""
    tok = lambda x: re.findall(r"[a-z0-9']+", x.lower())
    r, h = tok(ref), tok(hyp)
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
    return d[-1] / max(len(r), 1)


def cmd_eval_stt(a):
    """파일명 규칙: {문장ID}_{언어}_{녹음자}.wav  예) S01_zh_jiyeon.wav  (언어 생략 시 ko)
    지표: ko·zh·ja = CER(글자), en = WER(단어), 공통 = 키워드 재현율·지연"""
    cases = {c["id"]: c for c in json.loads((settings.data_dir / "test_multilang.json").read_text("utf-8"))["stt_cases"]}
    stt, rows = STTEngine(), []
    for f in sorted(Path(a.dir).rglob("*.*")):
        parts = f.stem.split("_")
        cid = parts[0]
        lang = parts[1] if len(parts) > 1 and parts[1] in settings.supported_langs else "ko"
        if cid not in cases or lang not in cases[cid]["text"]:
            continue
        ref, kws = cases[cid]["text"][lang], cases[cid]["keywords"][lang]
        t0 = time.perf_counter()
        try:
            res = stt.transcribe(f.read_bytes(), lang, f.name)
            hyp, err = res.text, None
        except Exception as e:  # noqa: BLE001
            hyp, err = "", getattr(e, "code", str(e))
        ms = (time.perf_counter() - t0) * 1000
        metric, score = ("WER", wer(ref, hyp)) if lang == "en" else ("CER", cer(ref, hyp))
        norm = lambda x: x.replace(" ", "").lower()
        hit = sum(norm(k) in norm(hyp) for k in kws)
        rows.append({"file": f.name, "lang": lang, "metric": metric, "score": round(score, 3), "latency_ms": round(ms),
                     "keyword_recall": f"{hit}/{len(kws)}", "hyp": hyp, "error": err})
    for r in rows:
        print(r)
    by = {}
    for r in rows:
        by.setdefault(r["lang"], []).append(r)
    for lang, rs in by.items():
        print(f"[{lang}] {rs[0]['metric']} 평균 {sum(r['score'] for r in rs)/len(rs):.3f} | 지연 {sum(r['latency_ms'] for r in rs)/len(rs):.0f}ms | n={len(rs)}")
    if a.out:
        Path(a.out).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_perso_estimate(a):
    """사전 더빙 크레딧 예산: 소개 음성(ko 원본) 길이 × 대상 언어 수 × 모델별 단가. API 키 불필요"""
    from backend.services.voice import audio_check
    from backend.integrations.voice.perso import CREDIT_RATE_PER_SEC, estimate_credits
    targets = [l for l in settings.supported_langs if l != "ko"]
    rows, total = [], 0.0
    for vid in variants():
        src = next((settings.assets_dir / f"assets/intro/{vid}/intro_ko.{e}" for e in ("mp3", "wav")
                    if (settings.assets_dir / f"assets/intro/{vid}/intro_ko.{e}").exists()), None)
        if src:
            sec, how = audio_check.analyze(src.read_bytes()).duration_sec, "실측"
        else:
            sec, how = a.default_sec, "추정"
        rows.append((vid, sec, how))
        total += sec
    print(f"대상 언어 {len(targets)}개: {', '.join(targets)} · 재시도 여유 x{a.buffer}")
    for vid, sec, how in rows:
        print(f"  {vid}: {sec:5.1f}초 ({how})")
    print(f"  합계 {total:.1f}초")
    for m in CREDIT_RATE_PER_SEC:
        need = sum(estimate_credits(s, len(targets), m) for _, s, _ in rows) * a.buffer
        print(f"  {m:12} 약 {need:,.0f} 크레딧")
    print("※ 실제 차감액은 요청 전 Perso quota API(promotionExpectedUsedQuota)로 확인")


def cmd_perso_plan(_):
    """Perso 남은 크레딧 조회 (PERSO_API_KEY 필요)"""
    st = PersoClient().plan_status()
    res = st.get("result", st)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def _remaining(st) -> float | None:
    """plan status 응답에서 remainingQuota 숫자 찾기 (중첩 구조 대응)"""
    if isinstance(st, dict):
        for k, v in st.items():
            if k == "remainingQuota" and isinstance(v, (int, float)):
                return float(v)
            r = _remaining(v)
            if r is not None:
                return r
    elif isinstance(st, list):
        for v in st:
            r = _remaining(v)
            if r is not None:
                return r
    return None


def cmd_perso_test(a):
    """녹음 파일 1개로 Perso 더빙 실측 (캐릭터 목소리 미사용). 크레딧 차감·처리 시간 기록"""
    import shutil
    import subprocess
    from datetime import datetime

    import httpx

    from backend.services.voice import audio_check
    from backend.integrations.voice.perso import DONE, JobStore, dub_once, estimate_credits

    src = Path(a.source)
    if not src.exists():
        raise SystemExit(f"파일 없음: {src}")
    out_dir = SAMPLES / "perso_test"
    out_dir.mkdir(parents=True, exist_ok=True)
    up = src
    if src.suffix.lower() != ".mp3":  # 업로드 호환성: mp3로 변환
        ff = audio_check.find_ffmpeg()
        if not ff:
            raise SystemExit("ffmpeg 없음 (python -m pip install imageio-ffmpeg)")
        up = out_dir / (src.stem + ".mp3")
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-b:a", "128k", str(up)],
                       check=True, env=audio_check._ffmpeg_env())
    sec = audio_check.analyze(src.read_bytes()).duration_sec
    est = estimate_credits(sec, 1, "LINNET4")
    client = PersoClient()
    before = _remaining(client.plan_status())
    print(f"원본 {src.name} · {sec:.1f}초 · 예상 {est:.0f}크레딧(Linnet 4) · 남은 크레딧 {before}")
    if not a.yes:
        if input("진행할까요? (y/N) ").strip().lower() != "y":
            return
    t0 = time.perf_counter()
    job = dub_once(client, JobStore(settings.data_dir / "perso_jobs.json"), up, a.lang, "audio", a.retry_failed)
    elapsed = time.perf_counter() - t0
    after = _remaining(client.plan_status())
    used = (before - after) if (before is not None and after is not None) else None
    saved = None
    if job.status == DONE and job.download_url:
        saved = out_dir / f"{src.stem}_{a.lang}.mp3"
        with httpx.Client(timeout=120, follow_redirects=True) as h:
            r = h.get(job.download_url)
            r.raise_for_status()
            saved.write_bytes(r.content)
    print(f"상태 {job.status} · 처리 {elapsed:.0f}초 · 차감 {used} 크레딧 · 남은 {after}")
    if job.failure_reason:
        print("실패 사유:", job.failure_reason)
    if saved:
        print("결과 파일:", saved.relative_to(ROOT))
    rep = REPORTS / "04_Perso_실측.md"
    rep.parent.mkdir(exist_ok=True)
    if not rep.exists():
        rep.write_text("# Perso 더빙 실측\n\n| 일시 | 원본 | 길이(초) | 대상 | 상태 | 처리 시간(초) | 예상 크레딧 | 실제 차감 | 남은 크레딧 | 결과 파일 |\n"
                       "|---|---|---|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with rep.open("a", encoding="utf-8") as f:
        f.write(f"| {datetime.now():%Y-%m-%d %H:%M} | {src.name} | {sec:.1f} | ko→{a.lang} | {job.status} | {elapsed:.0f} | "
                f"{est:.0f} | {used if used is not None else '-'} | {after if after is not None else '-'} | "
                f"{saved.name if saved else '-'} |\n")
    print(f"기록: {rep.relative_to(ROOT)}")


def cmd_precheck(a):
    """사전검사(길이·무음·형식)만 실행 → 기준값 실측(D02)용. API 키 불필요."""
    from backend.services.voice import audio_check
    from backend.core.voice_errors import VoiceMediaError
    for f in sorted(Path(a.dir).rglob("*.*")):
        if f.suffix.lower() not in (".wav", ".mp3", ".webm", ".m4a", ".ogg"):
            continue
        try:
            st = audio_check.validate(f.read_bytes())
            verdict = "PASS"
        except VoiceMediaError as e:
            st, verdict = None, e.code
        info = f"{st.duration_sec:6.2f}s rms={st.rms:.4f} peak={st.peak:.2f}" if st else ""
        print(f"{verdict:20} {f.relative_to(a.dir)}  {info}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("checklist").set_defaults(fn=cmd_checklist)
    sub.add_parser("gen-intro").set_defaults(fn=cmd_gen_intro)
    d = sub.add_parser("dub-intro")
    d.add_argument("--lang", default="en")
    d.add_argument("--retry-failed", action="store_true")
    d.set_defaults(fn=cmd_dub_intro)
    e = sub.add_parser("eval-stt")
    e.add_argument("--dir", required=True)
    e.add_argument("--out")
    e.set_defaults(fn=cmd_eval_stt)
    pe = sub.add_parser("perso-estimate")
    pe.add_argument("--default-sec", type=float, default=20.0, help="원본 음성이 없을 때 가정할 길이(초)")
    pe.add_argument("--buffer", type=float, default=2.0, help="재시도·검수 여유 배수")
    pe.set_defaults(fn=cmd_perso_estimate)
    sub.add_parser("perso-plan").set_defaults(fn=cmd_perso_plan)
    pt = sub.add_parser("perso-test", help="녹음 파일 1개로 Perso 더빙 실측")
    pt.add_argument("--source", required=True)
    pt.add_argument("--lang", default="en")
    pt.add_argument("--retry-failed", action="store_true")
    pt.add_argument("--yes", action="store_true", help="확인 질문 없이 진행")
    pt.set_defaults(fn=cmd_perso_test)
    pc = sub.add_parser("precheck")
    pc.add_argument("--dir", required=True)
    pc.set_defaults(fn=cmd_precheck)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
