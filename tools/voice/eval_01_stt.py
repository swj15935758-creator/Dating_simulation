"""[1단계] STT(음성→텍스트) 모델 성능 평가 → results/stt_results.json, reports/01_STT_평가결과.md
실행: python -m tools.voice.eval_01_stt                 (실제 API, OPENAI_API_KEY 필요)
      python -m tools.voice.eval_01_stt --dry-run       (API 없이 동작만 확인, 수치는 의미 없음)

평가 대상(기본): gpt-transcribe, gpt-transcribe+kw(도메인 키워드 힌트), gpt-4o-transcribe, gpt-4o-mini-transcribe, whisper-1
지표: 오류율(ko=CER 글자, en=WER 단어), 키워드 재현율, 지연 p50/p95, 실패 건수, 성별·소음 조건별 오류율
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
import time
from collections import defaultdict
from datetime import datetime
from statistics import mean

from backend.integrations.voice.stt import _is_hallucination
from tools.voice.eval_common import (AUDIO_EXT, LANGS, REPORTS, RESULTS, ROOT, error_rate, keyword_hits, load_cases,
                                 load_domain_keywords, load_recorders, make_client, md_table, ms, p50_p95,
                                 parse_recording, pct, pick_best, timer)

DEFAULT_MODELS = ["gpt-transcribe", "gpt-transcribe+kw", "gpt-4o-transcribe", "gpt-4o-mini-transcribe", "whisper-1"]
STATUS = {"gpt-transcribe": "권장(신규)", "gpt-4o-transcribe": "종료 예정 2027-02-26",
          "gpt-4o-mini-transcribe": "종료 예정 2027-02-26", "whisper-1": "종료 예정 2027-02-26"}
W_ACC, W_SPEED, W_KW = 60, 25, 15  # 종합 점수 가중치(정확도 우선)


def transcribe(client, variant: str, data: bytes, filename: str, lang: str, kw: list[str]) -> str:
    base = variant.split("+")[0]
    kwargs = dict(model=base, file=(filename, data), response_format="json")
    if base == "gpt-transcribe":
        extra = {"languages": [lang]}
        if variant.endswith("+kw"):
            extra["keywords"] = kw
        kwargs["extra_body"] = extra
    else:
        kwargs["language"] = lang
        if base == "whisper-1":
            kwargs["temperature"] = 0
    return client.audio.transcriptions.create(**kwargs).text


def run(args) -> dict:
    cases = load_cases()
    recorders = load_recorders()
    files = []
    for f in sorted((ROOT / args.dir).rglob("*")):
        info = parse_recording(f) if f.suffix.lower() in AUDIO_EXT else None
        if info and info["id"] in cases and info["lang"] in LANGS:
            files.append((f, info))
    if args.limit:
        files = files[: args.limit]
    if not files:
        raise SystemExit(f"{args.dir} 에서 평가할 녹음 파일을 찾지 못했습니다. 먼저 python -m tools.voice.eval_00_check 실행")

    truth = {f.stem: cases[i["id"]]["text"][i["lang"]] for f, i in files}
    client = make_client(args.dry_run, truth)
    kw = {lang: load_domain_keywords(lang) for lang in LANGS}
    rows = []
    print(f"파일 {len(files)}개 × 모델 {len(args.models)}개 = {len(files) * len(args.models)}회 호출")
    for n, (f, info) in enumerate(files, 1):
        data = f.read_bytes()
        ref = truth[f.stem]
        for model in args.models:  # 파일마다 모델을 번갈아 호출 → 시간대별 서버 상태 차이를 고르게 분산
            hyp, err = "", None
            for attempt in range(2):
                try:
                    with timer() as t:
                        hyp = transcribe(client, model, data, f.name, info["lang"], kw[info["lang"]])
                    err = None
                    break
                except Exception as e:  # noqa: BLE001
                    err = f"{type(e).__name__}: {str(e)[:120]}"
                    time.sleep(1.5)
            metric, score = error_rate(info["lang"], ref, hyp) if not err else (("WER" if info["lang"] == "en" else "CER"), None)
            hit, tot = keyword_hits(cases[info["id"]]["keywords"][info["lang"]], hyp)
            rows.append({"file": f.name, "id": info["id"], "lang": info["lang"], "recorder": info["recorder"],
                         "gender": recorders.get(info["recorder"], "unknown"), "noise": info["noise"], "model": model,
                         "metric": metric, "score": score, "latency_ms": None if err else round(t["ms"]),
                         "kw_hit": hit if not err else 0, "kw_total": tot, "hyp": hyp, "ref": ref, "error": err,
                         "hallucination": bool(hyp) and _is_hallucination(hyp)})
        print(f"  [{n}/{len(files)}] {f.name}")
    return {"meta": {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "dry_run": args.dry_run, "models": args.models,
                     "files": len(files), "keywords_per_lang": {k: len(v) for k, v in kw.items()}}, "rows": rows}


def summarize(res: dict) -> tuple[dict, dict]:
    rows = res["rows"]
    s = defaultdict(dict)
    for model in res["meta"]["models"]:
        for lang in LANGS:
            rs = [r for r in rows if r["model"] == model and r["lang"] == lang]
            if not rs:
                continue
            ok = [r for r in rs if not r["error"]]
            clean = [r for r in ok if not r["noise"]]
            p50, p95 = p50_p95([r["latency_ms"] for r in ok])
            kt = sum(r["kw_total"] for r in rs)
            s[model][lang] = {
                "n": len(rs), "fail": len(rs) - len(ok), "metric": rs[0]["metric"],
                "err": mean(r["score"] for r in clean) if clean else None,
                "err_noise": mean(r["score"] for r in ok if r["noise"]) if any(r["noise"] for r in ok) else None,
                "err_f": mean(r["score"] for r in clean if r["gender"] == "female") if any(r["gender"] == "female" for r in clean) else None,
                "err_m": mean(r["score"] for r in clean if r["gender"] == "male") if any(r["gender"] == "male" for r in clean) else None,
                "kw": sum(r["kw_hit"] for r in rs) / kt if kt else None, "p50": p50, "p95": p95,
                "halluc": sum(r["hallucination"] for r in ok)}
    # 종합 점수: 언어별 60×(1-오류율) + 25×(최고속도/속도) + 15×키워드 → 성공률을 곱한 뒤 언어 평균
    score = {}
    for lang in LANGS:
        best = min((v[lang]["p50"] for v in s.values() if lang in v and v[lang]["p50"]), default=None)
        for model, v in s.items():
            if lang not in v or v[lang]["err"] is None:
                continue
            x = v[lang]
            sc = W_ACC * (1 - min(x["err"], 1)) + W_SPEED * (best / x["p50"] if best and x["p50"] else 0) + W_KW * (x["kw"] or 0)
            sc *= (x["n"] - x["fail"]) / x["n"]
            score.setdefault(model, {})[lang] = sc
    total = {m: mean(v.values()) for m, v in score.items() if len(v) == len([l for l in LANGS if any(l in x for x in s.values())])}
    return s, {"by_lang": score, "total": total}


def report(res: dict, s: dict, sc: dict) -> str:
    meta, rows = res["meta"], res["rows"]
    ranking = sorted(sc["total"].items(), key=lambda kv: -kv[1])
    L = [f"# 1단계: STT 모델 성능 평가\n",
         f"- 평가 일시: {meta['date']} · 녹음 파일 {meta['files']}개 · 모델 {len(meta['models'])}개"
         + (" · **모의 실행(dry-run): 수치는 의미 없음**" if meta["dry_run"] else ""),
         "- 오류율: 한국어 = 글자 오류율(CER), 영어 = 단어 오류율(WER). 낮을수록 좋음. 소음 녹음은 별도 집계",
         f"- `gpt-transcribe+kw`: 게임 도메인 단어집(ko {meta['keywords_per_lang']['ko']}개, en {meta['keywords_per_lang']['en']}개)을 키워드 힌트로 전달\n"]
    if ranking:
        best, bs = ranking[0]
        runner = ranking[1] if len(ranking) > 1 else None
        L.append("## 결론\n")
        rec, why = pick_best(ranking)
        L.append(f"- **추천: `{rec}`** — {why}")
        L.append(f"- 점수 1위 `{best}` ({bs:.1f}점)" + (f" · 2위 `{runner[0]}` ({runner[1]:.1f}점)" if runner else ""))
        L.append(f"- 종합 점수 = 언어별 [정확도 {W_ACC} + 속도 {W_SPEED} + 키워드 {W_KW}] × 성공률의 평균\n")
    hdr = ["모델", "지원 상태", "언어", "오류율", "여성", "남성", "소음", "키워드", "지연 p50", "지연 p95", "실패", "환각"]
    tr = []
    for model in meta["models"]:
        for lang in LANGS:
            x = s.get(model, {}).get(lang)
            if x:
                tr.append([f"`{model}`", STATUS.get(model.split("+")[0], "-"), f"{lang} ({x['metric']})", pct(x["err"]),
                           pct(x["err_f"]), pct(x["err_m"]), pct(x["err_noise"]), pct(x["kw"]), ms(x["p50"]), ms(x["p95"]),
                           x["fail"], x["halluc"]])
    L.append("## 1. 모델 × 언어 결과\n\n" + md_table(hdr, tr))
    L.append("\n## 2. 종합 점수\n\n" + md_table(["순위", "모델", "ko 점수", "en 점수", "종합"],
             [[i, f"`{m}`", f"{sc['by_lang'][m].get('ko', 0):.1f}", f"{sc['by_lang'][m].get('en', 0):.1f}", f"**{t:.1f}**"]
              for i, (m, t) in enumerate(ranking, 1)]))
    # 모델 간 결과가 크게 갈린 문장
    by_file = defaultdict(dict)
    for r in rows:
        if r["score"] is not None:
            by_file[r["file"]][r["model"]] = r
    spread = sorted(((max(v["score"] for v in d.values()) - min(v["score"] for v in d.values()), f, d)
                     for f, d in by_file.items() if len(d) > 1), key=lambda x: -x[0])[:8]
    if spread and spread[0][0] > 0:
        L.append("\n## 3. 모델 간 결과가 크게 갈린 문장 (직접 들어보고 판단할 후보)\n")
        for gap, f, d in spread:
            if gap <= 0:
                break
            L.append(f"**{f}** — 정답: {next(iter(d.values()))['ref']}\n")
            L.append(md_table(["모델", "오류율", "인식 결과"], [[f"`{m}`", pct(r["score"]), r["hyp"]] for m, r in d.items()]) + "\n")
    fails = [r for r in rows if r["error"]]
    if fails:
        L.append("\n## 4. 호출 실패\n\n" + md_table(["모델", "파일", "오류"], [[f"`{r['model']}`", r["file"], r["error"]] for r in fails[:15]]))
        if any(r["model"].endswith("+kw") for r in fails):
            L.append("\n- `+kw` 변형이 실패했다면 키워드 파라미터 형식이 다를 수 있음 → 공식 문서 확인 후 재실행")
    L.append("\n## 5. 해석 시 주의\n\n- 녹음자 수가 적으면(언어·성별당 1명) 개인 발음 영향이 큼 → D08에 녹음자 추가 후 재평가\n"
             "- 지연은 네트워크 상태에 따라 달라짐. 같은 시간대에 번갈아 호출해 편향을 줄였음\n"
             "- 원본 결과: `results/stt_results.json`")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="samples/rec")
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--limit", type=int, default=0, help="앞에서부터 N개 파일만(빠른 확인용)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    res = run(args)
    s, sc = summarize(res)
    res["summary"], res["scores"] = s, sc
    RESULTS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    (RESULTS / "stt_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    md = report(res, s, sc)
    (REPORTS / "01_STT_평가결과.md").write_text(md, encoding="utf-8")
    print(md)
    print("→ reports/01_STT_평가결과.md, results/stt_results.json 저장")


if __name__ == "__main__":
    main()
