"""TTS 한국어 숫자 읽기 규칙: 고유어 수 / 한자어 수"""
import pytest

from backend.services.voice.ko_numbers import native, normalize_ko_numbers as n, sino


@pytest.mark.parametrize("src,want", [
    # 고유어: 개수·나이·시·순서·1~99
    ("사과 3개", "사과 세 개"), ("사람 2명", "사람 두 명"), ("20개", "스무 개"), ("21명", "스물한 명"),
    ("25살", "스물다섯 살"), ("102살", "백이 살"), ("만 25세", "만 이십오 세"),
    ("9시", "아홉 시"), ("9시 30분", "아홉 시 삼십 분"), ("9:30", "아홉 시 삼십 분"), ("17시", "열일곱 시"),
    ("1번째", "첫 번째"), ("2째", "둘째"), ("3시간", "세 시간"), ("영화 3편", "영화 세 편"),
    # 한자어: 날짜·분초·금액·계산·번호·학년·층·쪽·100 이상
    ("2026년 11월 30일", "이천이십육 년 십일월 삼십 일"), ("6월", "유월"), ("10월", "시월"),
    ("15분 20초", "십오 분 이십 초"), ("5,000원", "오천 원"), ("10000원", "만 원"), ("2+3=5", "이 더하기 삼은 오"),
    ("010-1234-5678", "공일공, 일이삼사, 오육칠팔"), ("470번 버스", "사백칠십 번 버스"), ("302호", "삼백이 호"),
    ("2학년", "이 학년"), ("8층", "팔 층"), ("100쪽", "백 쪽"), ("120000원", "십이만 원"), ("50%", "오십 퍼센트"),
])
def test_rules(src, want):
    assert n(src) == want


def test_helpers():
    assert sino(2026) == "이천이십육" and sino(10000) == "만" and sino(110000) == "십일만"
    assert native(1) == "한" and native(1, False) == "하나" and native(99) == "아흔아홉" and native(100) == "백"
    assert n("숫자 없는 문장") == "숫자 없는 문장"


def test_tts_applies_only_to_korean(cfg, tmp_path):
    from dataclasses import replace
    from types import SimpleNamespace as NS

    from backend.integrations.voice.tts import TTSEngine
    seen = []
    client = NS(audio=NS(speech=NS(create=lambda **kw: seen.append(kw["input"]) or NS(content=b"x" * 4000))))
    eng = TTSEngine(replace(cfg, provider="openai", openai_api_key="k", tts_cache_dir=tmp_path), client)
    eng.synthesize("사과 3개 주세요", "A_M", "ko")
    eng.synthesize("I have 3 apples", "A_M", "en")
    assert seen[0] == "사과 세 개 주세요" and seen[1] == "I have 3 apples"
