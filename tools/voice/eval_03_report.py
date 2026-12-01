"""[3단계] STT·TTS 종합 평가 및 모델 추천 → reports/03_종합평가_모델추천.md
실행: python -m tools.voice.eval_03_report
입력: results/stt_results.json(1단계), results/tts_results.json(2단계), reports/02_TTS_청취평가지.csv(팀 청취 점수, 선택)
청취 점수가 비어 있으면 객관 지표만으로 '잠정' 추천을 내고, 점수를 채운 뒤 다시 실행하면 최종 추천으로 바뀜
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


import csv
import json
from collections import defaultdict
from datetime import datetime
from statistics import mean

from tools.voice.eval_common import LANGS, REPORTS, RESULTS, md_table, ms, pct, pick_best

W_MOS, W_CLEAR, W_SPEED = 40, 30, 30          # 청취 점수가 있을 때
W_CLEAR_ONLY, W_SPEED_ONLY = 50, 50            # 청취 점수가 없을 때(잠정)
STT_STATUS = {"gpt-transcribe": "권장(신규)"}
DEPRECATED_NOTE = "종료 예정"


def load(name):
    p = RESULTS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load_mos() -> dict:
    """{model: {lang: {"nat": 평균, "pron": 평균, "n": 응답 수}}}"""
    key_p, csv_p = RESULTS / "tts_blind_key.json", REPORTS / "02_TTS_청취평가지.csv"
    if not (key_p.exists() and csv_p.exists()):
        return {}
    key = json.loads(key_p.read_text(encoding="utf-8"))
    acc = defaultdict(lambda: defaultdict(lambda: {"nat": [], "pron": []}))
    with open(csv_p, encoding="utf-8-sig") as fp:
        for row in csv.DictReader(fp):
            k = key.get(row.get("blind_id", "").strip())
            if not k:
                continue
            for col, field in (("자연스러움(1-5)", "nat"), ("발음 정확도(1-5)", "pron")):
                try:
                    v = float(row.get(col, "") or "nan")
                except ValueError:
                    continue
                if 1 <= v <= 5:
                    acc[k["model"]][k["lang"]][field].append(v)
    out = {}
    for m, langs in acc.items():
        for lang, d in langs.items():
            if d["nat"] or d["pron"]:
                out.setdefault(m, {})[lang] = {"nat": mean(d["nat"]) if d["nat"] else None,
                                               "pron": mean(d["pron"]) if d["pron"] else None,
                                               "n": max(len(d["nat"]), len(d["pron"]))}
    return out


def tts_scores(tts: dict, mos: dict) -> tuple[dict, bool]:
    s = tts["summary"]
    has_mos = any(mos.values())
    score = {}
    for lang in LANGS:
        best = min((v[lang]["ttfb50"] for v in s.values() if lang in v and v[lang]["ttfb50"]), default=None)
        for m, v in s.items():
            x = v.get(lang)
            if not x or x["rt_err"] is None:
                continue
            speed = best / x["ttfb50"] if best and x["ttfb50"] else 0
            clear = 1 - min(x["rt_err"], 1)
            if has_mos:
                mm = mos.get(m, {}).get(lang)
                vals = [z for z in ((mm or {}).get("nat"), (mm or {}).get("pron")) if z is not None]
                mval = mean(vals) if vals else None
                sc = W_MOS * ((mval or 0) / 5) + W_CLEAR * clear + W_SPEED * speed
            else:
                sc = W_CLEAR_ONLY * clear + W_SPEED_ONLY * speed
            sc *= (x["n"] - x["fail"]) / x["n"]
            score.setdefault(m, {})[lang] = sc
    total = {m: mean(v.values()) for m, v in score.items() if len(v) == len(LANGS)}
    return {"by_lang": score, "total": total}, has_mos


def main():
    stt, tts = load("stt_results.json"), load("tts_results.json")
    if not stt and not tts:
        raise SystemExit("1·2단계 결과가 없습니다. eval_01_stt, eval_02_tts를 먼저 실행하세요.")
    mos = load_mos()
    dry = (stt or {}).get("meta", {}).get("dry_run") or (tts or {}).get("meta", {}).get("dry_run")
    L = [f"# 3단계: STT·TTS 종합 평가 및 모델 추천\n", f"- 작성: {datetime.now():%Y-%m-%d %H:%M} · 지원 언어: 한국어·영어"
         + (" · **모의 실행 결과 포함: 수치는 의미 없음**" if dry else "") + "\n"]

    stt_best = tts_best = None
    # ---------- STT ----------
    if stt:
        tot = sorted(stt["scores"]["total"].items(), key=lambda kv: -kv[1])
        stt_best, stt_why = pick_best(tot)
        rows = []
        for m, t in tot:
            x = stt["summary"][m]
            rows.append([f"`{m}`", STT_STATUS.get(m.split("+")[0], DEPRECATED_NOTE), pct(x.get("ko", {}).get("err")),
                         pct(x.get("en", {}).get("err")), ms(x.get("ko", {}).get("p50")), ms(x.get("en", {}).get("p50")),
                         pct(mean([x[l]["kw"] for l in LANGS if l in x and x[l]["kw"] is not None])), f"**{t:.1f}**"])
        stt_md = md_table(["모델", "지원", "ko 오류율(CER)", "en 오류율(WER)", "ko 지연", "en 지연", "키워드", "종합"], rows)
    # ---------- TTS ----------
    if tts:
        sc, has_mos = tts_scores(tts, mos)
        tot = sorted(sc["total"].items(), key=lambda kv: -kv[1])
        tts_best, tts_why = pick_best(tot)
        rows = []
        for m, t in tot:
            x = tts["summary"][m]
            mm = mos.get(m, {})
            mos_txt = lambda l: "-" if not mm.get(l) else f"{mean([z for z in (mm[l]['nat'], mm[l]['pron']) if z is not None]):.2f} (n={mm[l]['n']})"
            rows.append([f"`{m}`", ms(x["ko"]["ttfb50"]), ms(x["en"]["ttfb50"]), pct(x["ko"]["rt_err"]), pct(x["en"]["rt_err"]),
                         mos_txt("ko"), mos_txt("en"), f"**{t:.1f}**"])
        tts_md = md_table(["모델", "ko TTFB", "en TTFB", "ko 왕복 오류", "en 왕복 오류", "ko 청취", "en 청취", "종합"], rows)

    # ---------- 결론 ----------
    L.append("## 결론\n")
    if stt_best:
        L.append(f"- **STT 추천: `{stt_best}`**" + (" (도메인 키워드 힌트 사용)" if stt_best.endswith("+kw") else "") + f" — {stt_why}")
    if tts_best:
        L.append(f"- **TTS 추천: `{tts_best}`** — {tts_why}" + ("" if has_mos else " · **잠정**(청취 점수 입력 전, 객관 지표만 반영)"))
    if stt and tts and stt_best and tts_best:
        sp = mean(stt["summary"][stt_best][l]["p50"] for l in LANGS)
        tp = mean(tts["summary"][tts_best][l]["ttfb50"] for l in LANGS)
        L.append(f"- 음성 왕복 예상 지연(STT p50 + TTS 첫 음성): 약 {ms(sp + tp)} + LLM 응답 시간")
    L.append("\n`.env` 설정:\n\n```\nSTT_MODEL=" + (stt_best or "gpt-transcribe").split("+")[0] + "\nTTS_MODEL=" + (tts_best or "gpt-4o-mini-tts") + "\n```")
    if stt_best and stt_best.endswith("+kw"):
        L.append("\n- 키워드 힌트는 코드 반영 필요: STT 호출 시 `keyword_synonyms.json`의 해당 언어 단어집을 `keywords`로 전달")
    if stt:
        L.append("\n## 1. STT 비교 (1단계 요약)\n\n" + stt_md +
                 "\n\n- 종합 = 언어별 [정확도 60 + 속도 25 + 키워드 15] × 성공률의 평균 · 상세: `reports/01_STT_평가결과.md`")
    if tts:
        w = f"청취 {W_MOS} + 명료도 {W_CLEAR} + 속도 {W_SPEED}" if has_mos else f"명료도 {W_CLEAR_ONLY} + 속도 {W_SPEED_ONLY} (청취 점수 미반영)"
        L.append("\n## 2. TTS 비교 (2단계 + 청취)\n\n" + tts_md + f"\n\n- 종합 = 언어별 [{w}] × 성공률의 평균 · 청취 = 자연스러움·발음 평균(5점 만점)"
                 "\n- 상세: `reports/02_TTS_평가결과.md`")
    L.append("\n## 3. 결정 근거와 한계\n\n"
             "- 정확도·속도·키워드(STT), 명료도·첫 음성 지연·청취 점수(TTS)를 같은 녹음·같은 문장으로 비교\n"
             "- 녹음자 수가 적어 개인 발음의 영향이 큼 → D08 중간 평가 때 녹음자를 늘려 재실행\n"
             "- OpenAI TTS 모델은 모두 2027-01-06, gpt-transcribe 외 STT 모델은 2027-02-26 종료 예정 → 인계 문서(D13)에 대체 계획 명시\n"
             "- 이번 평가는 **모델 선정**까지만. 캐릭터 4명의 목소리 선정·생성은 모델 확정 후 별도 진행")
    L.append("\n## 4. 다음 단계\n\n1. 팀 리뷰 후 STT·TTS 모델 확정 → `.env`·D01 문서 '팀 결정' 표에 기록\n"
             "2. (TTS 잠정이면) 청취평가지 작성 → `eval_03_report` 재실행\n"
             "3. 확정 모델로 캐릭터 목소리 후보 생성·투표 (별도 단계)")
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / "03_종합평가_모델추천.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    print(f"\n→ {out.name} 저장")


if __name__ == "__main__":
    main()
