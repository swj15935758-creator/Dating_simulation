# HEARTLINE 11/30 정식 UI 업데이트

기존 Production UI에 적용하는 변경 파일입니다. 기존 src/frontend/app.py를 백업 후 이 파일로 교체하세요. design.py, theme.json, ui_api.py, requirements-ui.txt, assets 및 팀 backend는 그대로 유지합니다.

## 실행
src/frontend에서 `uv run --with-requirements requirements-ui.txt streamlit run app.py`

## 회원가입 전 준비
팀에서 확정한 개인정보 수집 및 이용 동의 전문을 `assets/terms/privacy.txt`, 서비스 이용약관 전문을 `assets/terms/service.txt`에 UTF-8로 저장하세요. 두 문서가 없거나 비어 있으면 가입이 차단됩니다. 실제 약관을 임의 작성하지 않았습니다. 두 동의는 기본 미체크, 가입 검증 전용이며 DB에는 저장하지 않습니다. 기능정의서 AUTH-101/123이 데이터정의서 흐름표의 구버전 약관 제외 문구와 충돌하여 최신 기능정의서 기준으로 반영했습니다.

## 연동 변경 사항 (HTTP 제안 규격, 팀 확정 필요)
- POST /auth/signup: login_id, name, password, age(정수), privacy_agreed(bool), terms_agreed(bool). 서버에서 모두 재검증 후 커밋 성공 응답.
- GET /games 및 GET /games/{id}: 기존 Game 응답에 user_type(null 또는 1~300자 유형명 및 설명), user_feedback(null) 추가.
- GET /games/{id}/turns 및 Game.turns: turn_number, user_utterance, ai_response, current_affection, current_trust. 내부 피처/프롬프트는 반환하지 않음.
- POST /games/{id}/turns: user_utterance, expected_turn, request_id. 기존 user_message 변경. 동일 턴·발화 재요청은 저장 결과 재사용.
- POST /games/{id}/analysis: 완료 게임의 분석 재시도. 서버는 소유권과 completed 여부 확인, 기존 user_type 재사용, NULL일 때만 분석 및 별도 트랜잭션 저장. 성공 후 UI 재조회. 15턴 엔딩 커밋 이후 자동 분석 최초 실행은 서버 책임이며 UI가 중복 호출하지 않음. 실패해도 점수/엔딩 유지.
- POST /games/{id}/opening: expected_episode. 실패한 EP 오프닝 재생성 및 동일 EP 캐싱. 이후 GET /games/{id}의 opening_dialogue에 반영. 정상 오프닝 전 발화 차단.
- 이전 API 규격 중 변경되지 않은 경로는 기존 README 참조. API-101에서 확정된 HTTP 경로는 점수 서버 /health, /score뿐이며 위 게임 API는 제안임. 실제 Python 서비스 함수 및 인증 규격에 맞춰 어댑터 변경 필요.

## 확인 및 제한
Python 구문 검사를 수행했습니다. 실제 팀 서버, DB, Streamlit 브라우저 및 STT/TTS는 실행 검증하지 않았습니다. 서버 인증/소유권, 원자적 커밋, 분석 검증과 자동 분석은 백엔드 구현이 필요합니다. 비밀번호 해시는 실제 서비스에서는 반드시 적용할 것을 권장하며 UI는 비밀번호 저장을 수행하지 않습니다. user_feedback은 표시하지 않습니다. 기존 디자인 파일은 수정하지 않았습니다.
