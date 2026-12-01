"""4개 언어(ko·en·zh·ja) 회귀 테스트: 언어 판정·금지표현·STT 환각 필터·합성 음성 사전검사·키워드 택소노미."""
import json
from pathlib import Path

import pytest

from backend.services.voice import audio_check
from backend.core.voice_errors import VoiceMediaError
from backend.integrations.voice.stt import STTEngine, _is_hallucination
from backend.services.voice.validator import TAXONOMY, detect_lang, validate_npc_reply

ROOT = Path(__file__).resolve().parents[2]   # 저장소 최상위 (samples/ 는 git에 올리지 않음)
from backend.core.voice_paths import DATA  # noqa: E402

ML = json.loads((DATA / "test_multilang.json").read_text("utf-8"))
SYN = json.loads((DATA / "keyword_synonyms.json").read_text("utf-8"))
MANIFEST = ROOT / "samples/synthetic/manifest.json"
LANGS_ALL = ("ko", "en", "zh", "ja")  # 데이터셋에는 4개 언어가 남아 있음(판정 회귀용)
LANGS = ("ko", "en")  # 서비스 지원 언어


@pytest.mark.parametrize("case", ML["stt_cases"], ids=lambda c: c["id"])
def test_parallel_sentences_detected_as_own_language(case):
    assert set(LANGS) <= set(case["text"])
    for lang, text in case["text"].items():
        assert detect_lang(text) == lang, (case["id"], lang, text)


@pytest.mark.parametrize("case", ML["lang_check_cases"], ids=lambda c: c["id"])
def test_npc_reply_language_and_forbidden(case):
    issues = validate_npc_reply(case["text"], "A_F", case["lang"])
    if case["expect"] == "ok":
        assert issues == [], issues
    else:
        assert any(i.startswith(case["expect"]) for i in issues), issues


@pytest.mark.parametrize("case", ML["stt_hallucination_cases"], ids=lambda c: c["lang"] + ":" + c["text"][:8])
def test_stt_hallucination_filter_all_langs(case):
    assert _is_hallucination(case["text"])


def test_real_sentences_not_flagged_as_hallucination():
    for case in ML["stt_cases"]:
        for text in case["text"].values():
            assert not _is_hallucination(text), text


@pytest.mark.parametrize("lang", LANGS)
def test_stt_accepts_supported_languages(cfg, speech, lang):
    assert STTEngine(cfg).transcribe(speech, lang).lang == lang


@pytest.mark.parametrize("lang", ["fr", "zh", "ja"])
def test_stt_rejects_unsupported_language(cfg, speech, lang):
    with pytest.raises(VoiceMediaError) as e:
        STTEngine(cfg).transcribe(speech, lang)
    assert e.value.code == "V009_LANG_UNSUPPORTED"


def test_expected_keywords_in_taxonomy_with_four_language_synonyms():
    for case in ML["stt_cases"]:
        for cat, val, _ in case["analysis_expect"].get("keywords", []):
            assert val in TAXONOMY[cat], (case["id"], cat, val)
            assert set(LANGS) <= set(SYN[cat][val]), (cat, val)


def test_intro_scripts_in_four_languages():
    chars = json.loads((DATA / "characters.json").read_text("utf-8"))
    for t in chars["types"]:
        assert set(LANGS) <= set(t["self_intro"])
        for lang, text in t["self_intro"].items():
            assert detect_lang(text) == lang


# ---------- 합성 음성 (python -m tools.voice.gen_synthetic_audio 로 생성) ----------
manifest = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else {"edge": [], "speech": []}
needs_audio = pytest.mark.skipif(not MANIFEST.exists(), reason="합성 음성 미생성")


def _verdict(path: Path) -> str:
    try:
        audio_check.validate(path.read_bytes())
        return "pass_precheck"
    except VoiceMediaError as e:
        return e.code


@needs_audio
@pytest.mark.parametrize("item", manifest["edge"], ids=lambda i: Path(i["file"]).name)
def test_edge_audio_expected_verdict(item):
    assert _verdict(ROOT / item["file"]) == item["expect"], item["desc"]


@needs_audio
def test_all_synthetic_speech_passes_precheck():
    bad = [i["file"] for i in manifest["speech"] if _verdict(ROOT / i["file"]) != "pass_precheck"]
    assert not bad and len(manifest["speech"]) == 14 * 4, bad
