from backend.services.voice.emotion import detect_emotion, emotion_instructions


def test_detect():
    assert detect_emotion("ㅋㅋ 진짜 웃겨요") == "laugh"
    assert detect_emotion("헐, 정말요?") == "surprise"
    assert detect_emotion("미안해요, 늦었네요") == "sorry"
    assert detect_emotion("어떤 영화 좋아하세요?") == "curious"
    assert detect_emotion("오늘 정말 즐거웠어요!") == "excited"
    assert detect_emotion("그렇군요.") == "neutral"


def test_instructions_by_type_and_affinity():
    a = emotion_instructions("고마워요.", "A", 20)
    b = emotion_instructions("고마워요.", "B", 80)
    assert "monotone" in a and "restrained" in a and "careful" in a
    assert "lively" in b and "affectionate" in b and "Warm" in b
