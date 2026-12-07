from backend.services.llm_service import (
    generate_character_response,
    analyze_conversation
)

from backend.services.translation_service import build_analysis_context
from backend.services.episode_manager import build_fixed_opening
from backend.services.empathy_service import predict_empathy_types
from backend.services.score_service import predict_score

from backend.services.game_manager import (
    complete_turn,
    get_current_episode,
    update_scores
)

from backend.core.config.settings import TURNS_PER_EPISODE


# ==========================================
# XGBoost 입력 특성
# ==========================================

LLM_FEATURES = [
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match"
]

EMPATHY_FEATURES = [
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice"
]

PYTHON_FEATURES = [
    "repetition_count",
    "previous_affection",
    "previous_trust"
]

ALL_FEATURES = (
    LLM_FEATURES
    + EMPATHY_FEATURES
    + PYTHON_FEATURES
)


# ==========================================
# 1. 대화에 필요한 Context 구성
# ==========================================

def build_question_progress(
    current_history: list,
    previous_history: list,
    completed_turns: int,
    question_rules: dict
) -> dict:
    """확정 NPC 대화에서 질문 진행 상황을 구성한다.

    물음표 기준 질문 수는 참고값이다. 이전 EP 기반 질문인지 여부는
    실제 대화의 의미를 확인해야 하므로 임의로 확정하지 않는다.
    """
    question_turns = []
    for record in current_history:
        message = record.get("character_message", "")
        if isinstance(message, str) and ("?" in message or "？" in message):
            question_turns.append(record.get("turn"))

    # 한 NPC 응답에 물음표가 여러 개 있어도 질문 턴은 한 번만 센다.
    question_count = len(question_turns)
    allow_final_question = question_rules.get("allow_final_turn_question", False)
    last_question_turn = TURNS_PER_EPISODE if allow_final_question else TURNS_PER_EPISODE - 1
    remaining_question_turns = max(0, last_question_turn - completed_turns)

    # 이전 EP 기반 질문 여부는 단순 키워드나 물음표로 판단할 수 없다.
    needs_memory_review = bool(previous_history and current_history)

    return {
        "question_count": question_count,
        "question_turns": question_turns,
        "question_count_method": "question_mark_estimate",
        "memory_question_count": None if needs_memory_review else 0,
        "memory_question_count_needs_review": needs_memory_review,
        "remaining_question_turns": remaining_question_turns,
        "min_question_turns_remaining_estimate": max(
            0, question_rules.get("min_question_turns", 0) - question_count
        ),
        "question_allowed_this_turn": completed_turns < last_question_turn,
    }


def build_conversation_context(state: dict, episode: dict = None) -> dict:
    """현재 EP의 턴, 이전 대화 및 질문 진행 정보를 GPT에 전달한다."""
    if episode is None:
        episode = get_current_episode(state)

    history = state.get("conversation_history", [])
    current_episode = state["current_episode"]
    completed_turns = state["current_turn"]
    previous_episode_ids = {str(n) for n in range(1, current_episode)}

    # 원본 대화 레코드를 참조한다. 영어 분석용 번역 시 deepcopy가
    # 공유 참조를 유지하여 전체 기록과 EP별 기록의 번역이 일치한다.
    previous_history = [
        record for record in history
        if isinstance(record, dict)
        and str(record.get("episode")) in previous_episode_ids
    ]
    current_history = [
        record for record in history
        if isinstance(record, dict)
        and str(record.get("episode")) == str(current_episode)
    ]

    question_rules = episode.get("question_rules", {})
    question_progress = build_question_progress(
        current_history, previous_history, completed_turns, question_rules
    )

    return {
        "conversation_history": history,
        "previous_episode_history": previous_history,
        "current_episode_history": current_history,
        "current_episode": current_episode,
        "conversation_count": state["total_turn"],
        "current_episode_turn": completed_turns + 1,
        "completed_episode_turns": completed_turns,
        "max_episode_turns": TURNS_PER_EPISODE,
        "date_goal": episode.get("date_goal", ""),
        "question_rules": question_rules,
        "question_progress": question_progress,
        "affection": state["affection"],
        "trust": state["trust"],
        "previous_behavior": state.get("previous_behavior", ""),
        "relationship_state": state.get("relationship_state", ""),
        "memory": state.get("memory", [])
    }


# ==========================================
# 2. AI Hub 입력용 대화 기록 구성
# ==========================================

def build_empathy_context(context: dict) -> dict:
    """
    게임 대화 기록을 AI Hub 모델 입력 형식으로 변환한다.

    기존 함수와의 호환성을 위해 유지한다.
    현재 사용자 발언 기반 공감 분석에서는 사용하지 않는다.
    """

    history = context.get("conversation_history", [])
    empathy_history = []

    if not isinstance(history, list):
        return {"conversation_history": empathy_history}

    for record in history:

        if not isinstance(record, dict):
            continue

        # 게임 기록: user_message / character_message
        if "user_message" in record:

            user_text = record.get("user_message", "")
            character_text = record.get("character_message", "")

            if isinstance(user_text, str) and user_text.strip():
                empathy_history.append({
                    "role": "speaker",
                    "text": user_text
                })

            if isinstance(character_text, str) and character_text.strip():
                empathy_history.append({
                    "role": "listener",
                    "text": character_text
                })

            continue

        # 기존 role / text 형식
        role = record.get("role")
        text = record.get("text", record.get("content", ""))

        if not isinstance(text, str) or not text.strip():
            continue

        if role in ("user", "speaker", "human"):
            normalized_role = "speaker"

        elif role in ("assistant", "listener", "character", "ai"):
            normalized_role = "listener"

        else:
            continue

        empathy_history.append({
            "role": normalized_role,
            "text": text
        })

    return {
        "conversation_history": empathy_history
    }


# ==========================================
# 3. 반복 대화 횟수 계산
# ==========================================

def calculate_repetition_count(
    state: dict,
    user_message: str
) -> int:
    """최근 사용자 메시지와 동일한 문장이 반복된 횟수를 계산한다."""

    current_message = " ".join(
        user_message.strip().lower().split()
    )

    history = state.get("conversation_history", [])

    if not isinstance(history, list):
        return 0

    recent_messages = [
        record.get("user_message", "")
        for record in history[-3:]
        if isinstance(record, dict)
    ]

    repetition_count = 0

    for previous_message in recent_messages:

        if not isinstance(previous_message, str):
            continue

        normalized_message = " ".join(
            previous_message.strip().lower().split()
        )

        if current_message == normalized_message:
            repetition_count += 1

    return min(3, repetition_count)


# ==========================================
# 4. AI Hub 공감 유형 점수 검증
# ==========================================

def extract_empathy_features(empathy_result: dict) -> dict:
    """
    AI Hub 공감 유형별 예측 점수 4개를 추출한다.
    """

    if not isinstance(empathy_result, dict):
        raise ValueError(
            "AI Hub 분석 결과 형식이 올바르지 않습니다."
        )

    scores = empathy_result.get("scores")

    if not isinstance(scores, dict):
        raise ValueError(
            "AI Hub 공감 유형별 점수가 없습니다."
        )

    empathy_features = {}

    for feature_name in EMPATHY_FEATURES:

        if feature_name not in scores:
            raise ValueError(
                f"AI Hub 점수에 '{feature_name}' 항목이 없습니다."
            )

        try:
            score = float(scores[feature_name])

        except (TypeError, ValueError):
            raise ValueError(
                f"AI Hub 점수 '{feature_name}'이 숫자가 아닙니다."
            )

        # 공감 특징값 범위 확인
        if not 0.0 <= score <= 1.0:
            raise ValueError(
                f"AI Hub 점수 '{feature_name}'이 허용 범위를 벗어났습니다."
            )

        empathy_features[feature_name] = score

    return empathy_features


# ==========================================
# 5. XGBoost 입력 특성 구성
# ==========================================

def build_score_features(
    analysis: dict,
    empathy_features: dict,
    state: dict,
    user_message: str
) -> dict:
    """
    GPT 분석 6개
    + AI Hub 공감 유형 점수 4개
    + Python 관리 특성 3개

    총 13개 특성을 구성한다.
    """

    if not isinstance(analysis, dict):
        raise ValueError(
            "GPT 분석 결과 형식이 올바르지 않습니다."
        )

    llm_features = analysis.get("features")

    if not isinstance(llm_features, dict):
        raise ValueError(
            "GPT 분석 결과에 features가 없습니다."
        )

    features = {}

    # 1. GPT 분석 특성 6개
    for feature_name in LLM_FEATURES:

        if feature_name not in llm_features:
            raise ValueError(
                f"GPT 분석 특성 '{feature_name}'이 없습니다."
            )

        try:
            features[feature_name] = float(
                llm_features[feature_name]
            )

        except (TypeError, ValueError):
            raise ValueError(
                f"GPT 분석 특성 '{feature_name}'이 숫자가 아닙니다."
            )

    # 2. AI Hub 공감 유형 특성 4개
    features.update(empathy_features)

    # 3. Python 관리 특성 3개
    features["repetition_count"] = calculate_repetition_count(
        state,
        user_message
    )

    # 점수 계산 전 기존 점수 사용
    features["previous_affection"] = state["affection"]
    features["previous_trust"] = state["trust"]

    # 최종 특성 개수 확인
    if len(features) != 13:
        raise ValueError(
            f"XGBoost 입력 특성이 13개가 아닙니다. "
            f"현재: {len(features)}개"
        )

    return features


# ==========================================
# 6. 직전 캐릭터 발언 가져오기
# ==========================================

def get_previous_character_message(state: dict) -> str:
    """
    사용자 발언 이전의 캐릭터 대사를 가져온다.

    에피소드 첫 턴:
        현재 에피소드 오프닝 대사 사용

    에피소드 두 번째 턴부터:
        직전 캐릭터 응답 사용

    아직 생성하지 않은 이번 턴 캐릭터 답변은
    분석에 사용하지 않는다.
    """

    current_episode = state["current_episode"]
    current_turn = state["current_turn"]

    # ======================================
    # 에피소드 첫 턴: 오프닝 대사 사용
    # ======================================

    if current_turn == 0:

        episode_openings = state.get(
            "episode_openings", {}
        )

        if isinstance(episode_openings, dict):

            opening = episode_openings.get(
                current_episode
            )

            # JSON 저장 과정에서 키가 문자열로 변환된 경우
            if opening is None:
                opening = episode_openings.get(
                    str(current_episode)
                )

            # 오프닝이 문자열인 경우
            if isinstance(opening, str) and opening.strip():
                return opening.strip()

            # 오프닝이 딕셔너리 형태인 경우
            if isinstance(opening, dict):

                for key in (
                    "reply",
                    "character_message",
                    "opening_dialogue",
                    "text",
                    "content"
                ):

                    message = opening.get(key, "")

                    if isinstance(message, str) and message.strip():
                        return message.strip()

        # 서버 재시작 등으로 캐시가 비어 있으면 고정 오프닝을 다시 구성한다.
        episode = get_current_episode(state)
        if episode.get("fixed_opening"):
            return build_fixed_opening(state, episode)

        # 이전 버전 설정과의 호환성을 위해 기존 기본값 유지
        return "[직전 캐릭터 발언 기록 없음]"

    # ======================================
    # 두 번째 턴부터: 직전 캐릭터 응답 사용
    # ======================================

    history = state.get(
        "conversation_history", []
    )

    if isinstance(history, list):

        for record in reversed(history):

            if not isinstance(record, dict):
                continue

            # 현재 에피소드 대화만 확인
            if record.get("episode") not in (
                current_episode,
                str(current_episode),
                None
            ):
                continue

            character_message = record.get(
                "character_message", ""
            )

            if (
                isinstance(character_message, str)
                and character_message.strip()
            ):
                return character_message.strip()

    # 실제 발언이 없음을 GPT에 전달
    return "[직전 캐릭터 발언 기록 없음]"


# ==========================================
# 7. 사용자 대화 처리
# ==========================================

def process_user_turn(
    state: dict,
    user_message: str,
    *,
    include_internal: bool = False
) -> dict:
    """
    사용자 메시지 한 건을 처리한다.

    GPT 사용자 발언 분석
    → AI Hub 사용자 공감 유형 분석
    → XGBoost 입력 특성 구성
    → XGBoost 점수 예측
    → 이번 턴 예상 점수 계산
    → 최신 점수 기반 GPT 답변 생성
    → 실제 게임 상태 업데이트

    이 함수 한 번이 실제 게임의 한 턴이다.
    """

    # ======================================
    # 빈 메시지 확인
    # ======================================

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("대화 내용을 입력해 주세요.")

    user_message = user_message.strip()

    # ======================================
    # 게임 종료 여부 확인
    # ======================================

    if state["is_finished"]:
        raise ValueError("이미 종료된 게임입니다.")

    # ======================================
    # 다음 에피소드 이동 여부 확인
    # ======================================

    if state["can_transition"]:
        raise ValueError(
            "다음 에피소드로 이동한 후 대화할 수 있습니다."
        )

    # 캐릭터 정보
    persona = state["persona"]

    # 현재 에피소드 정보
    episode = get_current_episode(state)

    # GPT에 전달할 기존 Context
    context = build_conversation_context(state, episode)

    # 점수 계산 전 기존 점수 보관
    previous_affection = state["affection"]
    previous_trust = state["trust"]

    # 직전 캐릭터 발언 확인
    previous_character_message = get_previous_character_message(
        state
    )

    # ======================================
    # 현재 에피소드 마지막 턴 확인
    # ======================================

    is_final_turn = (
        state["current_turn"] == TURNS_PER_EPISODE - 1
    )

    # ======================================
    # 1단계: GPT 사용자 발언 분석
    # ======================================

    # 이번 턴의 캐릭터 답변을 생성하기 전에
    # 사용자 발언과 직전 대화 문맥을 분석한다.

    language = state.get("language", "ko")
    analysis_context = context
    analysis_message = user_message
    analysis_previous_character = previous_character_message

    if language == "en":
        analysis_context, analysis_message, analysis_previous_character = build_analysis_context(
            context, user_message, previous_character_message
        )

    analysis = analyze_conversation(
        persona=persona,
        context=analysis_context,
        episode=episode,
        user_message=analysis_message,
        character_message=analysis_previous_character
    )

    if not isinstance(analysis, dict):
        raise ValueError(
            "GPT 대화 분석 결과가 올바르지 않습니다."
        )

    print("\n===== GPT 분석 완료 =====")

    # ======================================
    # 2단계: AI Hub 사용자 공감 유형 분석
    # ======================================

    try:

        # 신규 XGBoost 학습 데이터와 동일하게
        # 현재 사용자 발언만 분석한다.

        empathy_result = predict_empathy_types(
            context={
                "conversation_history": []
            },
            user_message=analysis_message,
            character_message=""
        )

        # AI Hub 점수 4개 추출 및 검증
        empathy_features = extract_empathy_features(
            empathy_result
        )

        # 분석 기록에도 저장
        analysis["empathy_types"] = empathy_result.get(
            "labels", []
        )

        analysis["empathy_type_scores"] = empathy_features

        print("\n===== AI Hub 사용자 공감 유형 분석 =====")
        print("예측 유형:", empathy_result.get("labels", []))
        print("유형별 점수:", empathy_features)

    except Exception as e:
        raise RuntimeError(
            f"AI Hub 공감 유형 분석에 실패했습니다: {e}"
        ) from e

    # ======================================
    # 3단계: XGBoost 입력 특성 구성
    # ======================================

    features = build_score_features(
        analysis,
        empathy_features,
        state,
        user_message
    )

    print("\n===== XGBoost 입력 특성 =====")

    for feature_name in ALL_FEATURES:
        print(
            f"{feature_name}: {features[feature_name]}"
        )

    # ======================================
    # 4단계: XGBoost 점수 예측
    # ======================================

    personality_type = persona["personality_type"]

    score_prediction = predict_score(
        personality_type,
        features
    )

    print("\n===== XGBoost 예측 결과 =====")
    print(score_prediction)

    # ======================================
    # 5단계: 점수 변화량 제한
    # ======================================

    affection_change = max(
        -10,
        min(
            10,
            float(score_prediction["affection_change"])
        )
    )

    trust_change = max(
        -10,
        min(
            10,
            float(score_prediction["trust_change"])
        )
    )

    # ======================================
    # 6단계: 이번 턴 예상 최신 점수 계산
    # ======================================

    # 실제 게임 상태를 변경하지 않고
    # 기존 update_scores()로 예상 점수만 계산한다.

    temporary_state = {
        "affection": previous_affection,
        "trust": previous_trust
    }

    expected_score = update_scores(
        state=temporary_state,
        affection_change=affection_change,
        trust_change=trust_change
    )

    expected_affection = expected_score["affection"]
    expected_trust = expected_score["trust"]

    print("\n===== 이번 턴 예상 점수 =====")

    print(
        f"호감도: "
        f"{previous_affection} → {expected_affection}"
    )

    print(
        f"신뢰도: "
        f"{previous_trust} → {expected_trust}"
    )

    # ======================================
    # 7단계: 최신 점수 기반 응답 Context 구성
    # ======================================

    # 기존 대화 문맥과 캐릭터 설정은 유지한다.
    # 캐릭터 응답에 전달하는 점수만 최신 값으로 변경한다.

    response_context = dict(context)
    # 사용자 호칭은 응답 생성에만 전달한다. 성은 game.py에서 이미 제외했다.
    response_context["user_name"] = (state.get("user_name") or "").strip()
    if language == "en":
        response_context["language"] = language

    response_context["affection"] = expected_affection
    response_context["trust"] = expected_trust

    # 이번 턴 이전의 점수
    response_context["previous_affection"] = previous_affection
    response_context["previous_trust"] = previous_trust

    # 실제 적용될 점수 변화량
    response_context["affection_change"] = (
        expected_affection - previous_affection
    )

    response_context["trust_change"] = (
        expected_trust - previous_trust
    )

    # 직전 캐릭터 발언 전달
    response_context["last_character_message"] = (
        previous_character_message
    )

    # ======================================
    # 8단계: GPT 캐릭터 답변 생성
    # ======================================

    # 이번 턴에 계산된 최신 호감도와 신뢰도를
    # 캐릭터 응답 생성에 반영한다.

    character_result = generate_character_response(
        persona=persona,
        context=response_context,
        episode=episode,
        user_message=user_message,
        is_final_turn=is_final_turn
    )

    character_message = character_result

    if not isinstance(character_message, str):
        raise ValueError(
            f"캐릭터 응답이 문자열이 아닙니다: "
            f"{character_result}"
        )

    if not character_message.strip():
        raise ValueError(
            "캐릭터 응답이 비어 있습니다."
        )

    # ======================================
    # 9단계: 실제 게임 상태 업데이트
    # ======================================

    # 캐릭터 응답 생성까지 정상 완료된 경우에만
    # 실제 점수, 대화 기록, 턴 수를 업데이트한다.
    #
    # complete_turn()에서 실제 점수를 한 번만 반영한다.

    turn_result = complete_turn(
        state=state,
        user_message=user_message,
        character_message=character_message,
        affection_change=affection_change,
        trust_change=trust_change,
        analysis=analysis
    )

    # ======================================
    # 10단계: 진행 결과 출력
    # ======================================

    print("\n===== 점수 반영 결과 =====")

    print(
        f"호감도: "
        f"{previous_affection} → {state['affection']}"
    )

    print(
        f"신뢰도: "
        f"{previous_trust} → {state['trust']}"
    )

    print("\n===== 게임 진행 상태 =====")

    print(
        f"현재 에피소드: {state['current_episode']}"
    )

    print(
        f"현재 턴: {state['current_turn']}"
    )

    print(
        f"전체 턴: {state['total_turn']}"
    )

    print(
        f"에피소드 마지막 턴 여부: {is_final_turn}"
    )

    # ======================================
    # 11단계: 사용자에게 보여줄 결과
    # ======================================

    # 기존 API 반환 구조 유지
    result = {
        "reply": character_message,
        "progress": turn_result["progress"]
    }

    # 내부 분석값은 기존 DB 저장 구조 유지
    if include_internal:

        import json

        result["db_result"] = {
            **features,

            "ai_response": character_message,

            "conversation_context": json.dumps(
                context,
                ensure_ascii=False,
                default=str
            ),

            "affection_change": (
                score_prediction["raw_affection_change"]
            ),

            "trust_change": (
                score_prediction["raw_trust_change"]
            ),

            "current_affection": state["affection"],

            "current_trust": state["trust"]
        }

    return result
