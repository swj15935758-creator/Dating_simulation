"""TTS 감정·억양 지시 만들기 (추가 API 호출 없음)

1) 공통 표현력 규칙: 단조롭게 읽지 않고 의미에 따라 음높이·속도·강세를 바꾼다
2) 유형별 표현 범위: 안정형은 절제하되 밋밋하지 않게, 즉흥형은 크게
3) 대사별 감정: 문장 부호·감탄사·단어로 감정을 추정해 그 감정의 말투를 덧붙인다
4) 관계 단계: 호감도가 높을수록 더 따뜻하고 친밀하게
"""
from __future__ import annotations

import re

PROSODY = (
    "DELIVERY: Talk like a real person in a relaxed, face-to-face conversation, not like a narrator or announcer. "
    "Start each sentence softly and naturally, as if simply continuing the conversation - do not punch, stress or "
    "pitch up the first word, and do not take a big dramatic breath before speaking. "
    "Let the intonation follow the meaning: rise gently at the end of questions, brighten a little on happy words, "
    "slow down and soften on sincere moments, with tiny natural pauses between thoughts. Keep it subtle, never exaggerated."
)
TYPE_RANGE = {
    "A": "Emotional range: restrained and calm, but never monotone - let quiet warmth and subtle feeling come through.",
    "B": "Emotional range: wide and lively - big, playful reactions with bouncy rhythm and clear smiles in the voice.",
}

# (감정, 판단 규칙, 말투 지시) — 위에서부터 먼저 맞는 것
EMOTIONS = [
    ("laugh", r"(ㅋㅋ|ㅎㅎ|하하|헤헤|크크|haha|lol|hehe)", "Laughing lightly and amused, with a giggle in the voice."),
    ("surprise", r"(헐|어머|우와|와!|진짜요\?|정말요\?|대박|설마|oh my|wow|really\?|no way)", "Genuinely surprised and excited, voice lifts up."),
    ("sorry", r"(미안|죄송|아쉽|속상|슬프|힘들|sorry|sad|miss you|unfortunately)", "Gentle, apologetic and a little sad; softer and slower."),
    ("shy", r"(부끄|쑥스|떨리|설레|좋아해|좋아하는 것 같|blush|nervous|i like you)", "Shy and fluttered, a little hesitant with a soft smile."),
    ("tease", r"(장난|놀리|에이~|흥|설마~|kidding|just joking|teasing)", "Playfully teasing and cheeky, with a sly grin."),
    ("excited", r"(!{1,}|최고|신나|재밌|좋아요!|가요!|amazing|awesome|let's go)", "Cheerful and excited, energetic with bright pitch."),
    ("curious", r"(\?|궁금|어때요|뭐예요|있어요\?|what|how|which|do you)", "Curious and interested, inviting the other person to answer, rising intonation at the end."),
    ("warm", r"(고마워|고맙|다행|좋네요|좋았어요|기억해|thank|glad|remember|nice)", "Warm and sincere, gently smiling."),
]


def detect_emotion(text: str) -> str:
    t = (text or "").lower()
    for name, pattern, _ in EMOTIONS:
        if re.search(pattern, t):
            return name
    return "neutral"


def emotion_instructions(text: str, type_key: str = "A", affinity: float | None = None) -> str:
    """대사에 맞는 감정·억양 지시문 (기존 캐릭터 지시문 뒤에 붙인다)"""
    parts = [PROSODY, TYPE_RANGE.get(type_key, "")]
    emo = detect_emotion(text)
    for name, _, how in EMOTIONS:
        if name == emo:
            parts.append(f"This line's emotion: {how}")
            break
    if affinity is not None:
        if affinity >= 70:
            parts.append("Relationship: close and affectionate - noticeably warmer and more intimate tone.")
        elif affinity >= 40:
            parts.append("Relationship: comfortable and friendly - relaxed and warm.")
        else:
            parts.append("Relationship: still getting to know each other - polite, a little careful.")
    return " ".join(p for p in parts if p)
