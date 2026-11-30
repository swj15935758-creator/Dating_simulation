# HEARTLINE 정식 프론트엔드 연동판

이 패키지는 UI만 제공합니다. DEMO, 임시 계정, 예시 NPC 대사, 가짜 점수, 로컬 이력 저장은 없습니다. 팀 FastAPI 서버의 실제 인증, DB 트랜잭션, GPT, XGBoost, STT/TTS 서비스에 의존합니다. 기존에 첨부한 score_server.py의 /score는 점수 예측 전용이며 아래 게임 API와 동일하지 않습니다.

## 설치 (Mac, 현재 src/frontend 위치 기준)

1. 기존 frontend를 백업하고 이 압축의 frontend 안의 app.py, ui_api.py, design.py, theme.json, requirements-ui.txt만 복사합니다. 기존 assets와 backend는 덮어쓰거나 삭제하지 않습니다. .streamlit은 원하는 경우에만 복사합니다. 이전 디자인을 유지하려면 theme.json을 백업하세요.
2. src/frontend 터미널에서 `uv run --with-requirements requirements-ui.txt streamlit run app.py` 실행. 기존 프로젝트의 uv 환경을 사용하며 의존성 추가는 해당 실행에만 적용됩니다.
3. src/.env에 `HEARTLINE_API_URL=http://127.0.0.1:8000` 설정 (팀 서버의 실제 주소로 변경).
4. 팀 FastAPI 서버의 실제 실행 명령은 팀의 main/router 파일 확인 후 사용하세요. 이 패키지는 서버를 임의 생성하지 않습니다.

## 화면
시작, 회원가입, 로그인, 캐릭터 선택, 이력, 게임, EP 결과, 엔딩. 최신 11/27 기능정의서에 따라 로그인 후 캐릭터 선택으로 이동. EP2 영화는 서버에서 선정(테스트 입력 제외). 5/10턴 결과 화면, 15턴 엔딩. UI는 서버에서 반환한 상태만 표시합니다. 인증되지 않은 경우 게임 조회 금지. TTS는 커밋된 턴만 요청.

## 디자인
- theme.json: 색상, 폰트, 크기, 이미지 경로, 소개문, BGM.
- design.py: CSS, 배경/인물 배치.
- app.py: 위젯, 화면 흐름.
- 기존 assets/backgrounds, characters, endings, bgm 그대로 사용. introductions/A_MALE.txt 등 선택적으로 추가. 엔딩 BGM은 theme.json의 bgm에 엔딩명을 키로 추가.
- 실제 이미지 누락 시 대체 영역 표시. BGM은 사용자 재생 방식.

## API 연결 계약 (제안, 실제 팀 라우터 확인 필요)
실제 라우터/스키마가 첨부되지 않았으므로 아래 URL과 응답은 신규 프론트엔드용 제안 규격입니다. 기존 서버가 구현했다고 가정하면 안 됩니다. 팀 API가 확정되면 ui_api.py 및 app.py의 호출/필드 매핑을 맞춰야 합니다. 보호된 API는 Bearer access token을 사용한다는 가정이며 실제 인증 방식에 맞게 조정하세요. HTTPS는 운영 환경에서 필수입니다.

| Method | Path | 요청 | 응답 |
|---|---|---|---|
| POST | /auth/signup | login_id, password, name | 성공 2xx |
| POST | /auth/login | login_id,password | {user:{user_id,name},access_token} |
| POST | /auth/logout | 없음 | 성공 2xx, 토큰 폐기 |
| GET | /characters | 없음 | [{character_id,personality_type,name,sex}] (sex=male/female) |
| POST | /games | game_id,character_id,language | Game |
| GET | /games | 없음 | Game 목록 (자기 소유만) |
| GET | /games/{game_id} | 없음 | Game |
| GET | /games/{game_id}/turns | 없음 | Turn 목록 |
| POST | /games/{game_id}/turns | user_message,expected_turn,request_id | 커밋 완료 Game |
| POST | /games/{game_id}/advance | expected_episode | 커밋 완료 Game |
| POST | /speech/transcribe | multipart file, language | {text} |
| POST | /games/{game_id}/tts | turn_number | audio/mpeg |

Game: game_id, character_name, personality_type(A/B), sex(male/female), started_at, status(playing/completed/closed), current_episode(1~3), current_turn(전체 완료 턴 0~15), affection, trust, ending_type(완료 시 엔딩명, 아니면 null), episode_name, scene_description, opening_dialogue, next_scene_description(전환 대기 시), language, turns(오름차순 Turn 배열).
Turn: turn_number(1~15), user_message, ai_response, affection, trust, request_id(턴 재시도 확인용). 내부 분석값, 시스템 프롬프트는 반환하지 않습니다.

서버 필수 책임: 인증/소유권 확인, 비밀번호 해싱, DB UNIQUE, 점수 및 턴 원자적 커밋, Idempotency-Key 재사용 시 동일 결과 반환, EP 전환 중복 차단, 응답 유실 후 요청 조회, 오프닝 생성 캐싱. 클라이언트는 생성 UUID/턴 요청 ID/EP 키를 재사용하지만 서버에서 이를 지원해야 중복 저장이 방지됩니다. 서버가 반환한 커밋 상태만 사용합니다. 팀에서 확정한 API 경로, 필드, 인증 방식으로 조정 전에는 실제 연동이 완료된 것이 아닙니다.

## 검증 및 제한
Python 구문 검사만 수행. 팀 FastAPI/DB/실제 API 키와 브라우저 렌더링은 검증되지 않았습니다. 원본 Keynote의 모든 슬라이드 시각적 픽셀 비교는 수행하지 않았으며 이전 UI 레이아웃과 최신 기능정의서를 기준으로 수정했습니다. Perso 영상 생성은 서버 계약이 미제공되어 생성 호출을 포함하지 않고 로컬 엔딩 영상 재생만 지원합니다. 서버 없이 시작/로그인 화면은 렌더링되지만 회원가입과 게임 실행은 실패하며 가짜 성공으로 처리하지 않습니다. 기존 테스트 엔진 및 모델은 이 압축에 포함하지 않습니다.
