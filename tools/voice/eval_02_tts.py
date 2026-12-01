"""[2단계] TTS(텍스트→음성) 모델 성능 평가 → results/tts_results.json, reports/02_TTS_평가결과.md, reports/02_TTS_청취평가지.csv
실행: python -m tools.voice.eval_02_tts              (실제 API)
      python -m tools.voice.eval_02_tts --dry-run    (API 없이 동작만 확인)

※ 캐릭터 목소리는 만들지 않습니다. 중립 문장(data/tts_eval_sentences.json)과 평가용 기본 목소리 2개로 '모델'만 비교합니다.
평가 대상(기본): tts-1, tts-1-hd, gpt-4o-mini-tts
객관 지표: 첫 음성 도착 시간(TTFB, 대화 체감 지연), 전체 생성 시간, 실시간 배율(RTF), 왕복 인식 오류율(TTS 음성을 STT로 다시
           받아써서 원문과 비교 → 발음 명료도), 실패 건수
주관 지표: 청취평가지(블라인드)로 자연스러움·발음 1~5점 → 3단계에서 합산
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
import csv
import json
import random
import shutil
import time
from collections import defaultdict
from datetime import datetime
from statistics import mean

from backend.services.voice.audio_check import analyze
from tools.voice.eval_common import (LANGS, REPORTS, RESULTS, ROOT, error_rate, make_client, md_table, ms, p50_p95, pct)

DEFAULT_MODELS = ["tts-1", "tts-1-hd", "gpt-4o-mini-tts"]
DEFAULT_VOICES = ["nova", "onyx"]  # 세 모델 공통 지원 목소리. 캐릭터 배정용이 아닌 평가용
STATUS = {"tts-1": "종료 예정 2027-01-06", "tts-1-hd": "종료 예정 2027-01-06", "gpt-4o-mini-tts": "종료 예정 2027-01-06"}
NEUTRAL = {"ko": "Speak natural, clear Korean at a relaxed conversational pace.",
           "en": "Speak natural, clear English at a relaxed conversational pace."}
OUT = SAMPLES / "tts_eval"


def synth(client, model, voice, text, lang, fmt):
    kwargs = dict(model=model, voice=voice, input=text, response_format=fmt)
    if model.startswith("gpt-4o"):
        kwargs["instructions"] = NEUTRAL[lang]
    t0 = time.perf_counter()
    ttfb, buf = None, bytearray()
    with client.audio.speech.with_streaming_response.create(**kwargs) as resp:
        for chunk in resp.iter_bytes(4096):
            if ttfb is None:
                ttfb = (time.perf_counter() - t0) * 1000
            buf += chunk
    return bytes(buf), ttfb, (time.perf_counter() - t0) * 1000


def asr(client, model, data, filename, lang):
    kwargs = dict(model=model, file=(filename, data), response_format="json")
    if model == "gpt-transcribe":
        kwargs["extra_body"] = {"languages": [lang]}
    else:
        kwargs["language"] = lang
    return client.audio.transcriptions.create(**kwargs).text


def run(args) -> dict:
    sents = [s for s in json.loads((DATA / "tts_eval_sentences.json").read_text(encoding="utf-8"))["sentences"]
             if s["lang"] in LANGS]
    fmt = "wav" if args.dry_run else "mp3"
    truth = {f"{s['id']}_{m}_{v}": s["text"] for s in sents for m in args.models for v in args.voices}
    client = make_client(args.dry_run, truth)
    rows = []
    total = len(sents) * len(args.models) * len(args.voices)
    print(f"문장 {len(sents)} × 모델 {len(args.models)} × 목소리 {len(args.voices)} = {total}개 생성 + 왕복 인식")
    k = 0
    for s in sents:
        for voice in args.voices:
            for model in args.models:  # 모델을 번갈아 호출해 시간대 편향 감소
                k += 1
                stem = f"{s['id']}_{model}_{voice}"
                path = OUT / model / voice / f"{s['id']}.{fmt}"
                row = {"id": s["id"], "lang": s["lang"], "type": s["type"], "listen": s["listen"], "model": model,
                       "voice": voice, "text": s["text"], "file": str(path.relative_to(ROOT)), "error": None}
                try:
                    data, ttfb, tot = synth(client, model, voice, s["text"], s["lang"], fmt)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    dur = analyze(data).duration_sec
                    hyp = asr(client, args.asr_model, data, f"{stem}.{fmt}", s["lang"])
                    metric, err = error_rate(s["lang"], s["text"], hyp)
                    row.update(ttfb_ms=round(ttfb), total_ms=round(tot), audio_sec=round(dur, 2),
                               rtf=round(tot / 1000 / dur, 3) if dur else None, metric=metric, rt_err=err, hyp=hyp,
                               chars_per_sec=round(len(s["text"]) / dur, 1) if dur else None)
                except Exception as e:  # noqa: BLE001
                    row["error"] = f"{type(e).__name__}: {str(e)[:120]}"
                rows.append(row)
                print(f"  [{k}/{total}] {stem} {'실패 ' + row['error'] if row['error'] else ''}")
    return {"meta": {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "dry_run": args.dry_run, "models": args.models,
                     "voices": args.voices, "asr_model": args.asr_model, "sentences": len(sents), "format": fmt},
            "rows": rows}


def make_blind_sheet(res: dict, seed: int = 20261126):
    """청취용 문장만 무작위 번호로 섞어 모델명을 숨긴 평가지 생성"""
    items = [r for r in res["rows"] if r["listen"] and not r["error"]]
    random.Random(seed).shuffle(items)
    blind_dir = OUT / "blind"
    if blind_dir.exists():
        shutil.rmtree(blind_dir)
    blind_dir.mkdir(parents=True)
    key = {}
    with open(REPORTS / "02_TTS_청취평가지.csv", "w", newline="", encoding="utf-8-sig") as fp:
        w = csv.writer(fp)
        w.writerow(["blind_id", "언어", "문장", "파일", "자연스러움(1-5)", "발음 정확도(1-5)", "평가자", "의견"])
        for i, r in enumerate(items, 1):
            bid = f"B{i:03d}"
            src = ROOT / r["file"]
            dst = blind_dir / f"{bid}{src.suffix}"
            shutil.copy(src, dst)
            key[bid] = {"model": r["model"], "voice": r["voice"], "id": r["id"], "lang": r["lang"]}
            w.writerow([bid, r["lang"], r["text"], str(dst.relative_to(ROOT)), "", "", "", ""])
    (RESULTS / "tts_blind_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(items)


def summarize(res: dict) -> dict:
    s = defaultdict(dict)
    for model in res["meta"]["models"]:
        for lang in LANGS:
            rs = [r for r in res["rows"] if r["model"] == model and r["lang"] == lang]
            ok = [r for r in rs if not r["error"]]
            if not rs:
                continue
            t50, t95 = p50_p95([r["ttfb_ms"] for r in ok])
            g50, _ = p50_p95([r["total_ms"] for r in ok])
            s[model][lang] = {"n": len(rs), "fail": len(rs) - len(ok), "metric": ok[0]["metric"] if ok else "-",
                              "ttfb50": t50, "ttfb95": t95, "total50": g50,
                              "rtf": mean(r["rtf"] for r in ok if r["rtf"]) if ok else None,
                              "rt_err": mean(r["rt_err"] for r in ok) if ok else None,
                              "cps": mean(r["chars_per_sec"] for r in ok if r["chars_per_sec"]) if ok else None}
    return s


def report(res: dict, s: dict, n_blind: int) -> str:
    meta = res["meta"]
    L = ["# 2단계: TTS 모델 성능 평가 (객관 지표)\n",
         f"- 평가 일시: {meta['date']} · 문장 {meta['sentences']}개 · 모델 {len(meta['models'])}개 · 평가용 목소리 {', '.join(meta['voices'])}"
         + (" · **모의 실행(dry-run): 수치는 의미 없음**" if meta["dry_run"] else ""),
         "- **캐릭터 목소리는 만들지 않았음.** 중립 문장 + 평가용 기본 목소리로 모델만 비교",
         f"- 왕복 인식 오류율: 생성 음성을 `{meta['asr_model']}`로 다시 받아써 원문과 비교(발음 명료도). 낮을수록 좋음",
         "- TTFB: 요청 후 첫 음성 조각이 도착하기까지 시간 = 대화에서 체감하는 대기 시간\n"]
    hdr = ["모델", "지원 상태", "언어", "TTFB p50", "TTFB p95", "전체 생성 p50", "실시간 배율", "왕복 인식 오류율", "초당 글자", "실패"]
    rows = []
    for model in meta["models"]:
        for lang in LANGS:
            x = s.get(model, {}).get(lang)
            if x:
                rows.append([f"`{model}`", STATUS.get(model, "-"), f"{lang} ({x['metric']})", ms(x["ttfb50"]), ms(x["ttfb95"]),
                             ms(x["total50"]), "-" if x["rtf"] is None else f"{x['rtf']:.2f}x", pct(x["rt_err"]),
                             "-" if x["cps"] is None else f"{x['cps']:.1f}", x["fail"]])
    L.append("## 1. 모델 × 언어 결과\n\n" + md_table(hdr, rows))
    L.append("\n- 실시간 배율 = 생성 시간 ÷ 음성 길이. 1보다 작으면 말하는 속도보다 빨리 생성됨")
    # 왕복 인식이 가장 나빴던 문장
    worst = sorted((r for r in res["rows"] if not r["error"]), key=lambda r: -r["rt_err"])[:6]
    if worst and worst[0]["rt_err"] > 0:
        L.append("\n## 2. 발음이 불명확했던 문장 (왕복 인식 오류 상위)\n\n" + md_table(
            ["모델", "목소리", "문장 유형", "원문", "다시 받아쓴 결과", "오류율"],
            [[f"`{r['model']}`", r["voice"], r["type"], r["text"], r["hyp"], pct(r["rt_err"])] for r in worst if r["rt_err"] > 0]))
    L.append(f"\n## 3. 청취 평가 (팀원 직접)\n\n- 평가지: `reports/02_TTS_청취평가지.csv` (블라인드 {n_blind}개, 모델명은 숨김)\n"
             "- 음성 파일: `samples/tts_eval/blind/B001…` 순서대로 듣고 엑셀에서 `자연스러움`·`발음 정확도`에 1~5점, `평가자`에 이름\n"
             "- 여러 명이 평가하면 행을 복사해 평가자별로 추가(평균으로 집계)\n"
             "- 저장 후 `python -m tools.voice.eval_03_report` 실행 → 청취 점수까지 합산한 최종 추천")
    L.append("\n## 4. 참고\n\n- OpenAI 공식 문서상 이 음성들은 영어에 최적화되어 있음 → 한국어 왕복 인식 오류율과 청취 점수를 특히 확인\n"
             "- 원본 결과: `results/tts_results.json` · 생성 음성: `samples/tts_eval/{모델}/{목소리}/`")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--voices", nargs="+", default=DEFAULT_VOICES)
    ap.add_argument("--asr-model", default="gpt-transcribe", help="왕복 인식에 쓸 STT 모델(1단계 1위 권장)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    res = run(args)
    res["summary"] = summarize(res)
    (RESULTS / "tts_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    n = make_blind_sheet(res)
    md = report(res, res["summary"], n)
    (REPORTS / "02_TTS_평가결과.md").write_text(md, encoding="utf-8")
    print(md)
    print("→ reports/02_TTS_평가결과.md, reports/02_TTS_청취평가지.csv, results/tts_results.json 저장")


if __name__ == "__main__":
    main()
