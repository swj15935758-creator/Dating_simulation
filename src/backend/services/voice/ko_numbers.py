"""TTS용 한국어 숫자 읽기: 숫자를 상황에 맞는 고유어/한자어 수로 바꾼다.

고유어 수(하나, 둘, 셋…)
  - 개수: 사과 3개 → 사과 세 개, 2명 → 두 명 (99까지, 100 이상은 한자어)
  - 나이: 25살 → 스물다섯 살 (100살 이상·'세'는 한자어: 25세 → 이십오 세)
  - 시: 9시 → 아홉 시, 17시 → 열일곱 시 / 분·초는 한자어: 9시 30분 → 아홉 시 삼십 분, 9:30 도 동일
  - 순서: 1번째 → 첫 번째, 2째 → 둘째
한자어 수(일, 이, 삼…)
  - 날짜·연도: 2026년 11월 30일 → 이천이십육 년 십일 월 삼십 일 (6월 → 유월, 10월 → 시월)
  - 분·초, 금액·계산: 5,000원 → 오천 원, 10000원 → 만 원, 2+3=5 → 이 더하기 삼은 오
  - 전화번호·버스·호수: 010-1234-5678 → 공일공 일이삼사 오육칠팔, 470번 버스 → 사백칠십 번 버스, 302호 → 삼백이 호
  - 학년·층·쪽: 2학년 → 이 학년, 8층 → 팔 층, 100쪽 → 백 쪽
  - 그 밖의 숫자와 100 이상: 한자어
화면 자막(원문)은 그대로 두고, TTS에 보내는 문장에만 적용한다.
"""
from __future__ import annotations

import re

_SINO_DIGIT = "영일이삼사오육칠팔구"
_NATIVE_UNIT = ["", "하나", "둘", "셋", "넷", "다섯", "여섯", "일곱", "여덟", "아홉"]
_NATIVE_UNIT_MOD = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]   # 명사 앞(관형) 형태
_NATIVE_TEN = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]
_ORDINAL = {1: "첫", 2: "두", 3: "세", 4: "네"}

# 고유어로 읽는 단위(개수·나이·시간 길이·횟수 등)
NATIVE_COUNTERS = ("개", "명", "살", "마리", "잔", "병", "권", "장", "송이", "그루", "켤레", "벌", "가지", "군데",
                   "사람", "시간", "달", "번", "곡", "채", "척", "자루", "통", "판", "알", "봉지", "그릇", "대", "편", "줄", "쌍", "끼")
# 한자어로 읽는 단위
SINO_COUNTERS = ("년", "월", "일", "분", "초", "원", "층", "학년", "쪽", "페이지", "호", "세", "개월", "주", "회", "등",
                 "위", "도", "퍼센트", "%", "점", "킬로", "km", "kg", "미터", "m", "센티", "cm", "인분", "박", "차", "기", "번지")


def sino(n: int) -> str:
    """한자어 수: 10000 → 만, 2026 → 이천이십육, 0 → 영"""
    if n == 0:
        return "영"
    if n < 0:
        return "마이너스 " + sino(-n)
    big = ["", "만", "억", "조", "경"]
    out, i = [], 0
    while n > 0:
        part = n % 10000
        if part:
            s = _sino4(part)
            if big[i] and s == "일" and i == 1:   # 일만 → 만
                s = ""
            out.append(s + big[i])
        n //= 10000
        i += 1
    return "".join(reversed(out))


def _sino4(n: int) -> str:
    s = ""
    for unit, place in (("천", 1000), ("백", 100), ("십", 10)):
        d = n // place % 10
        if d:
            s += ("" if d == 1 else _SINO_DIGIT[d]) + unit
    if n % 10:
        s += _SINO_DIGIT[n % 10]
    return s


def native(n: int, modifier: bool = True) -> str:
    """고유어 수(1~99). modifier=True면 명사 앞 형태(한/두/세/네/스무). 100 이상은 한자어"""
    if not 1 <= n <= 99:
        return sino(n)
    t, u = divmod(n, 10)
    if modifier and n == 20:
        return "스무"
    return _NATIVE_TEN[t] + (_NATIVE_UNIT_MOD if modifier else _NATIVE_UNIT)[u]


def digits(s: str) -> str:
    """숫자를 한 자리씩(전화·번호): 0 → 공"""
    return "".join("공" if c == "0" else _SINO_DIGIT[int(c)] for c in s if c.isdigit())


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def _month(n: int) -> str:
    return {6: "유", 10: "시"}.get(n, sino(n))


def _josa_eun(word: str) -> str:
    """받침 있으면 '은', 없으면 '는'"""
    ch = word[-1]
    return "은" if "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 else "는"


NUM = r"(\d{1,3}(?:,\d{3})+|\d+)"


def normalize_ko_numbers(text: str) -> str:
    if not text or not re.search(r"\d", text):
        return text
    t = text

    # 1) 전화번호: 010-1234-5678 → 공일공, 일이삼사, 오육칠팔
    t = re.sub(r"(?<!\d)(0\d{1,2})-(\d{3,4})-(\d{4})(?!\d)",
               lambda m: f"{digits(m[1])}, {digits(m[2])}, {digits(m[3])}", t)

    # 2) 시각 9:30 → 아홉 시 삼십 분
    t = re.sub(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)",
               lambda m: f"{native(int(m[1]))} 시" + (f" {sino(int(m[2]))} 분" if int(m[2]) else ""), t)

    # 3) 날짜: 연·월·일 (6월 유월, 10월 시월)
    t = re.sub(r"(?<!\d)(\d{1,4})\s*년(?!생)", lambda m: f"{sino(int(m[1]))} 년", t)
    t = re.sub(r"(?<!\d)(\d{1,2})\s*월", lambda m: f"{_month(int(m[1]))}월", t)
    t = re.sub(r"(?<!\d)(\d{1,2})\s*일(?![본요])", lambda m: f"{sino(int(m[1]))} 일", t)

    # 4) 시(고유어) / 분·초(한자어). '시간'(길이)은 아래 고유어 단위에서 처리
    t = re.sub(r"(?<!\d)(\d{1,2})\s*시(?!간|즌|리즈|티|작|청|험|장|민|설)", lambda m: f"{native(int(m[1]))} 시", t)

    # 5) 순서: 1번째 → 첫 번째, 3째 → 셋째
    t = re.sub(r"(?<!\d)(\d{1,2})\s*번째", lambda m: f"{_ORDINAL.get(int(m[1]), native(int(m[1])))} 번째", t)
    t = re.sub(r"(?<!\d)(\d{1,2})\s*째", lambda m: ("첫" if m[1] == "1" else native(int(m[1]), False)) + "째", t)

    # 6) 번호류(한자어): 470번 버스, 3번 출구, 302호
    t = re.sub(rf"(?<!\d){NUM}\s*번(?=\s*(버스|출구|선|게이트|트랙|홀|방|문제|좌석|라인))",
               lambda m: f"{sino(_num(m[1]))} 번", t)

    # 7) 계산: 2+3=5 → 이 더하기 삼은 오
    def calc(m):
        a, op, b, c = m[1], m[2], m[3], m[4]
        word = {"+": "더하기", "-": "빼기", "*": "곱하기", "×": "곱하기", "x": "곱하기", "/": "나누기", "÷": "나누기"}[op]
        rb = sino(_num(b))
        return f"{sino(_num(a))} {word} {rb}{_josa_eun(rb)} {sino(_num(c))}"
    t = re.sub(rf"{NUM}\s*([+\-*×x/÷])\s*{NUM}\s*=\s*{NUM}", calc, t)

    # 8) 소수: 3.5 → 삼 점 오 (단위보다 먼저)
    t = re.sub(r"(?<!\d)(\d+)\.(\d+)(?!\d)",
               lambda m: f"{sino(int(m[1]))} 점 {''.join(_SINO_DIGIT[int(d)] for d in m[2])} ", t)

    # 9) 단위별 읽기 (긴 단위 먼저)
    counters = sorted([(c, "native") for c in NATIVE_COUNTERS] + [(c, "sino") for c in SINO_COUNTERS],
                      key=lambda x: -len(x[0]))
    alt = "|".join(re.escape(c) for c, _ in counters)
    kind = dict(counters)

    def unit(m):
        n, c = _num(m[1]), m[2]
        if kind[c] == "native" and 1 <= n <= 99:
            return f"{native(n)} {c}"
        if c == "%":
            return f"{sino(n)} 퍼센트"
        return f"{sino(n)} {c}"
    t = re.sub(rf"(?<![\d.]){NUM}\s*({alt})", unit, t)

    # 10) 남은 숫자: 한자어
    t = re.sub(NUM, lambda m: sino(_num(m[1])), t)
    for a, b in (("km", "킬로미터"), ("kg", "킬로그램"), ("cm", "센티미터")):
        t = re.sub(rf"(?<=[가-힣\s]){a}\b", b, t)
    return re.sub(r"[ \t]{2,}", " ", t).strip()
