> 과거 API 2차 패치 기록이다. 최신 DB 및 실행 절차는 [통합_적용안내.md](../통합_적용안내.md)를 우선한다. `game_turns`에는 공감 특성 4개가 추가되었으며 기존 SQL에 반영했다.

# HEARTLINE API 2차: DB 연결 (UI 식별 코드 적용)

## 적용 범위

기존 `src.zip` (압축 내부에는 `backend/`, `frontend/`가 바로 있음)과 `HEARTLINE_API_1차_구현.zip`을 기준으로 작성했다. 이 ZIP은 1차 API 파일까지 포함하는 누적 패치이다. 프로젝트 루트에 압축을 풀면 `src/backend/`와 `tests/`에 반영된다. `src/src/`가 되도록 압축을 풀지 않는다. Git에서 변경 내역을 확인하고 적용한다.

기존 DB 담당자의 `connection.py`, SQL 36개, UI, score, 음성 코드 및 `.env`는 포함하거나 변경하지 않는다. `repositories/`는 사용하지 않는다. 이미 DB 담당자가 같은 이름의 `db.py`를 작성했다면 덮어쓰기 전에 함께 비교한다.

## API 서버 파일명 변경

기존 `src/backend/main.py`를 `src/backend/api_server.py`로 이름만 변경했다. 기존 main.py를 이미 적용했다면 새 파일 적용 후 기존 main.py를 삭제한다. Git으로 추적 중인 경우 `git rm -- src/backend/main.py`를 사용할 수 있다. 팀원이 추가로 수정했다면 먼저 비교한다. 실행 명령과 테스트 import도 변경했으며 내부 서버 로직은 유지했다.

## UI 식별 코드 적용

화면에 직접 연결되는 Router와 Schema에 기존 frontend/views의 ui01~ui09 식별 코드를 적용했다. 서로 다른 화면에서 사용하는 공통 API 및 자료형은 common_ 이름으로 유지한다. Service는 기존 `db_service.py` 하나를 유지하며 DB SQL, 인증, 점수, 음성 로직을 변경하지 않는다. 기존 14개 API와 2개 health API, 요청/응답 규격은 동일하다.

| 화면 | Router | Schema |
|---|---|---|
| UI01 / UI03 로그인 | common_auth_router.py | common_auth_schema.py |
| UI02 회원가입 | ui02_signup_router.py | ui02_signup_schema.py + common_auth_schema.py |
| UI04 캐릭터 선택·게임 시작 | ui04_character_router.py | ui04_character_schema.py + common_game_schema.py |
| UI05 대화·오프닝 | ui05_game_router.py | ui05_game_schema.py + common_game_schema.py |
| UI05 음성 | ui05_speech_router.py | ui05_speech_schema.py |
| UI06 전환 | ui06_transition_router.py | common_game_schema.py |
| UI07 엔딩 | 전용 API 없음, 공통 게임 상태 사용 | common_game_schema.py |
| UI08 이력 목록 | ui08_history_router.py | common_game_schema.py |
| UI09 이력 상세·분석 | ui09_history_detail_router.py | common_game_schema.py |
| 공통 게임 상태 조회 | common_game_router.py | common_game_schema.py |

### 이전 2차 파일 적용 이력이 있다면

ZIP 덮어쓰기는 기존 파일을 삭제하지 않는다. 프로젝트 루트에 압축을 풀고, 아래 9개 구형 Router/Schema 파일만 확인하여 삭제한다. Git으로 추적하는 파일이라면 다음 명령으로 삭제할 수 있다. 아직 추적되지 않은 구형 파일은 IDE에서 직접 삭제한다. 팀원이 수정한 내용이 있으면 먼저 비교한다.

```powershell
git rm --ignore-unmatch -- src/backend/routers/auth_router.py src/backend/routers/character_router.py src/backend/routers/game_router.py src/backend/routers/history_router.py src/backend/routers/speech_router.py src/backend/schemas/auth_schema.py src/backend/schemas/character_schema.py src/backend/schemas/game_schema.py src/backend/schemas/speech_schema.py
git status
```

`api_server.py`, `core/dependencies.py`, `services/db_service.py`의 import를 새 파일명에 맞춰 변경했다. 기존 frontend, database, core 설정 및 Service 처리 로직은 유지했다. OpenAPI 전체 내용 비교(동일), 기존 Router/Schema 테스트 및 SQLite 어댑터 DB Service 테스트 통과. 실제 NeonDB와 Streamlit 실행은 미검증.

## 신규/변경 파일 (1차 대비)

| 파일 | 역할 |
|---|---|
| src/backend/api_server.py | 실제 DBService 등록, DB 연결 상태 API, DB 오류 처리 |
| src/backend/database/db.py | 기존 SQL 로딩·매개변수 바인딩·조회 결과 딕셔너리 변환·트랜잭션 |
| src/backend/services/db_service.py | 회원가입/로그인, 게임 생성·조회, 에피소드 이동, 이력 조회 및 미연결 API 처리 |
| src/backend/core/security.py | 개발용 서버 메모리 토큰 발급·만료·폐기 |
| src/backend/core/episode_config.py | 기존 테스트 서버 EP 설정의 이름·장면 설명만 분리하여 사용 |
| tests/test_db_service.py | SQLite 어댑터를 사용한 기존 SQL 및 DB Service 통합 검사 |
| requirements-api-db.txt | API/DB 실행·테스트 의존성 |

## 실행 순서 (Windows PowerShell)

프로젝트 루트에서 기존 `src/backend/database/connection.py`와 SQL 파일들이 존재하는지 확인한다. 이번 작업은 테이블 생성 또는 기존 데이터 마이그레이션을 자동으로 실행하지 않는다. DB 담당자가 기존 SQL로 5개 테이블(45컬럼) 및 인덱스를 생성하고 실제 캐릭터 A/B 남녀 4종을 등록해야 한다.

```powershell
python -m pip install -r requirements-api-db.txt
```

`src/.env`에 DB 연결 정보를 설정한다. 아래 값은 예시이며 실제 접속 문자열로 바꾼다. `.env`는 Git에 커밋하지 않는다.

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
HEARTLINE_API_URL=http://127.0.0.1:8000
UI_PREVIEW_MODE=0
HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS=1
```

**주의:** 현재 원본 `create_users.sql`, `insert_user.sql`, `get/get_login_user.sql`은 원문 비밀번호 저장/대조를 사용하는 개발용 구조다. 이번 패치는 그 규격을 임의로 변경하지 않고, 명시적으로 `HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS=1`을 설정한 경우에만 가입/로그인을 허용한다. 실제 사용자 계정·실제 비밀번호로 사용하지 않는다. 공개 배포 전 반드시 안전한 비밀번호 해시 방식으로 DB 스키마와 인증 코드를 변경해야 한다. `SecretStr`은 마스킹이지 해시가 아니다.

서버 터미널:

```powershell
cd src
python -m uvicorn backend.api_server:app --reload --port 8000
```

- http://127.0.0.1:8000/docs : Swagger
- http://127.0.0.1:8000/health : API 및 Service 객체 등록 여부 (`service_connected: true`는 DB 접속 성공이 아님)
- http://127.0.0.1:8000/health/db : 실제 `SELECT 1` 성공 여부. 503이면 연결 문자열, 네트워크, 설치 라이브러리를 확인한다. 이 검사는 테이블 생성 여부까지 확인하지 않는다.

별도의 터미널에서 프로젝트 루트로 이동한 뒤:

```powershell
cd src/frontend
python -m streamlit run app.py
```

기존 Streamlit 환경에 필요한 패키지는 팀의 기존 의존성에 맞게 설치한다. `UI_PREVIEW_MODE=0`으로 실제 API를 사용해야 한다. 환경변수가 이미 별도로 설정된 경우 .env보다 우선 적용된다.

## API 현황

| API | 현재 처리 |
|---|---|
| POST /auth/signup | insert_user.sql 실행, 중복 409 |
| POST /auth/login | get/get_login_user.sql + get_user_by_id.sql 실행, 토큰 발급 |
| POST /auth/logout | 토큰 폐기, DB 기록 유지 |
| GET /characters | 캐릭터 4종 조회 |
| POST /games | 게임 행 생성/중복 요청 재사용, 0턴 20/20 |
| GET /games | 기존 SQL 기준 본인 완료 게임만 조회 |
| GET /games/{game_id} | 본인 게임 + 캐릭터 sex + EP 설정 + 대화 이력 반환 |
| GET /games/{game_id}/turns | 본인 게임 대화 조회, 내부 피처/문맥 비노출 |
| POST /games/{game_id}/advance | 5/10턴에서만 행 잠금 후 EP 변경, 재요청 중복 방지 |
| POST /games/{game_id}/opening | 501 (AI 미연결) |
| POST /games/{game_id}/turns | 501 (AI·score 미연결) |
| POST /games/{game_id}/analysis | 501 (AI 미연결) |
| POST /games/{game_id}/tts | 501 (TTS 미연결) |
| POST /speech/transcribe | 501 (STT 미연결) |

AI와 음성 기능이 없는 현재 UI는 게임 생성 후 오프닝 대기 화면에서 정지한다. 임의 응답이나 가짜 점수는 생성하지 않는다. DB에 이미 완료된 게임이 있다면 이력을 조회할 수 있다. 새로운 대화와 엔딩은 AI·score 연동 후 생성된다.

`get_game_history.sql`의 completed 조건은 원본 그대로 유지했다. 미완료 게임도 이력 목록에 표시하려면 팀과 협의하여 해당 SQL을 수정한다. 게임 상태는 현재 SQL에 따라 playing/completed만 허용한다.

## 데이터 흐름

Streamlit → ui_api.py (HTTP) → backend/api_server.py → routers → schemas 검증 → DBService → database/db.py → 기존 connection.py + SQL → PostgreSQL → JSON 응답 → UI Session State.

- 회원가입: 두 약관 및 값 검증 → users INSERT → 비밀번호를 제외한 사용자 정보 반환. 약관 이력은 원본 규칙대로 저장하지 않는다.
- 로그인: 원본 개발용 SQL로 계정 대조 → user 조회 → 토큰 발급 → UI에서 user/token 저장. 토큰은 8시간 유효, 서버 메모리에만 저장. 서버 재시작 시 재로그인 필요. 멀티 워커 또는 실서비스용 인증 방식이 아니다.
- 게임 시작: 인증된 사용자 ID, 캐릭터 ID, UI가 선발급한 game_id → INSERT → 동일 game_id의 소유자와 캐릭터 검증 → 초기값 및 EP 이름·장면 설명 응답 → UI에서 game 저장. 언어는 DB 컬럼이 없으므로 서버 메모리에서 유지하며 재시작 후 조회 시 기본 ko로 돌아간다. 오프닝은 None.
- 조회: game_sessions.user_id를 인증 ID로 제한. API 응답은 Pydantic Schema를 통해 내부 피처, 비밀번호 등 제외. 에피소드 이동은 기존 행 잠금/UPDATE SQL 사용.
- 저장: 턴 INSERT와 세션 점수 UPDATE의 연결은 AI·score 코드가 들어온 후 하나의 트랜잭션으로 구현할 예정이다. 현재는 턴 쓰기 없음.

## 테스트

프로젝트 루트에서:

```powershell
$env:PYTHONPATH = "$PWD\src"
python tests/test_api.py
python tests/test_db_service.py
```

첫 번째는 1차 Router/Schema 테스트용 Service를 사용하고, 두 번째는 SQLite 임시 파일과 어댑터로 기존 SQL의 매개변수 순서·반환 구조·Service/API 동작을 검사한다. 기존 SQL의 `%s` 바인딩과 PostgreSQL 전용 `FOR UPDATE OF gs`는 테스트 환경에서만 변환한다. 테스트 데이터는 임시 DB에만 생성된다. 실제 PostgreSQL의 제약조건, 행 잠금, 동시성, NeonDB 연결과 Streamlit 실제 렌더링은 별도 확인이 필요하다.

## 적용 전후 Git 확인

```powershell
git status
git diff
```

실제 DB 연결 및 화면 검증 후 필요한 파일만 add/commit/push 한다. `.env`와 테스트 DB, API 키를 추가하지 않는다.
