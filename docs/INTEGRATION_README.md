# HEARTLINE 전체 프로젝트 통합본

## 기준 및 변경 내역

`second_project.zip`을 기준으로 기존 UI, DB SQL 36개, 모델 4개, 음성·Perso 코드, 자산, 팀 문서를 유지했다. 마지막 API 패치에서 누락된 `src/backend/api_server.py`를 복원했다. `.git`, `.idea`, 실행 캐시 및 PyCharm 샘플 `main.py`는 포함하지 않는다. 로컬 프로젝트의 `.git`과 `.env`를 삭제하거나 덮어쓰지 않는다.

| 파일 | 변경 |
|---|---|
| src/backend/api_server.py | 메인 서버, 기존 Router 등록, DB/AI/음성 Service 연결 |
| src/backend/database/db.py | 턴 조회·INSERT·점수 UPDATE·엔딩·대화 유형 저장 SQL 연결 |
| src/backend/services/db_service.py | 오프닝, 15턴 흐름, 점수 저장, EP 이동, 엔딩 및 대화 분석, 음성 연결 |
| src/backend/integrations/ai.py | 원본 LLM 프롬프트와 분석 함수, 점수 서버 연결; DB 캐릭터명 및 언어 적용 |
| src/backend/integrations/game_voice.py | 원본 STT/TTS 엔진 연결, 실제 음성 설정 검사, 음성 오류 처리 |
| src/backend/score/test_server/ | 패키지 import 경로 정리, 키 지연 로딩 및 공통 .env 사용, 반올림 통일 |
| src/backend/core/voice_config.py | OPENAI_API_KEY 또는 AI_API_KEY 사용 |
| src/backend/integrations/voice/tts.py | 게임 API 호출 시 디스크 캐시를 사용하지 않는 선택 인자 추가 |
| src/frontend/ui_api.py | src/.env 및 루트 .env 로딩 |
| .env.example | 필요한 환경변수 추가 |
| tests/test_full_game.py | 15턴 통합 회귀 테스트 |

Repository 추가 및 Service 파일 분리는 하지 않았다. UI 식별 코드가 있는 Router/Schema 파일명과 14개 UI API 주소는 유지했다. 음성 담당자의 `routers/voice.py`는 삭제하지 않았으나 메인 서버에는 등록하지 않는다. 게임 음성은 인증이 적용된 `ui05_speech_router.py`만 사용한다. Perso 제작용 API는 관리자 인증·파일 경로 검증 후 별도 운영해야 하며 현재 게임 중 호출하지 않는다. 원본 음성 모듈의 구형 AI 분석 검증 규격은 최신 6개 ML 특징값 규격과 다르므로 게임 점수에는 적용하지 않는다.

## 1. 설치 및 환경변수

기존 프로젝트 루트에서 파일을 병합한다. `.git`을 유지하고 `git diff`로 팀원 변경과 충돌 여부를 확인한다. 처음 여는 경우에도 압축 파일의 루트를 PyCharm에서 연다. Python 가상환경에 설치한다.

```powershell
python -m pip install -r requirements.txt
```

`.env.example`을 참고하여 `src/.env`에 실제 값을 설정한다. 기존 .env가 있다면 필요한 항목만 추가한다. DB와 OpenAI 키를 Git에 올리지 않는다.

```dotenv
DATABASE_URL=실제_NeonDB_접속주소
OPENAI_API_KEY=실제_OpenAI_API_키
HEARTLINE_API_URL=http://127.0.0.1:8000
SCORE_API_URL=http://127.0.0.1:8765
UI_PREVIEW_MODE=0
VOICE_PROVIDER=openai
HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS=1
```

원본 DB는 비밀번호 원문을 사용하는 개발용 설계다. 위 마지막 값은 테스트 계정에만 사용한다. 기본 템플릿은 0으로 설정했다. 실제 서비스 배포 전에 비밀번호 해시 저장·대조를 적용해야 한다. 인증 토큰, 언어, 오프닝은 단일 서버 프로세스 메모리에 보관한다. 서버 재시작 시 인증과 임시 상태가 초기화되므로 다중 워커·지속적인 이어하기는 지원하지 않는다. STT/TTS의 모델명과 키워드 설정은 음성 담당자 원본 설정을 사용하며 실제 API 지원 여부는 팀 계정에서 확인해야 한다. 키가 없으면 실게임에서 mock 음성을 반환하지 않는다.

NeonDB에 테이블 5개 및 인덱스가 생성되어 있고 A/B 남녀 캐릭터 4개가 등록되어 있어야 한다. 기존 SQL 스키마/데이터를 자동 생성, 삭제, 마이그레이션하지 않는다.

## 2. 실행 순서

세 터미널을 각각 프로젝트 루트에서 연다.

터미널 1: 메인 API
```powershell
cd src
python -m uvicorn backend.api_server:app --reload --port 8000
```

터미널 2: XGBoost 점수 서버
```powershell
cd src
python -m uvicorn backend.score.test_server.score_server:app --port 8765
```

터미널 3: 사용자 화면
```powershell
cd src/frontend
python -m streamlit run app.py
```

- 메인 API 문서: http://127.0.0.1:8000/docs
- DB 접속 확인: http://127.0.0.1:8000/health/db (`SELECT 1` 검사)
- 점수 모델 상태: http://127.0.0.1:8765/health (`models_loaded: true`)
- 사용자 화면: http://127.0.0.1:8501

기존 AI 테스트 화면도 `streamlit run src/backend/score/test_server/app.py`로 별도 실행할 수 있다. 메인 게임에는 이 테스트 화면을 실행하지 않아도 된다.

## 3. 처리 흐름

회원가입 → 로그인 → 캐릭터 선택 → DB 게임 생성 → LLM 오프닝 → 사용자 확정 발화 → LLM 답변/6개 특징 분석 → 9개 모델 입력 → 점수 서버 → 턴·점수 DB 트랜잭션 → 화면 출력 및 선택적 TTS. EP1/2의 5턴/10턴에서 다음 EP 버튼으로 전환. 15턴과 엔딩은 같은 트랜잭션으로 처리하며 분석 실패는 확정 엔딩을 되돌리지 않는다. 이력 화면에서 분석을 재시도할 수 있다.

DB에는 기존 5개 테이블과 점수 규칙을 그대로 사용한다. 완료된 게임만 이력에 표시하는 원본 SQL 및 상태 `playing/completed`를 유지한다. 점수 반올림은 기존 기능정의서의 Python round()로 통일한다. EP2 영화 세부 정보는 UI 입력 항목이 없어 원본 에피소드 설정을 유지했다. 모델 재학습이나 기존 캐릭터 데이터 변경은 하지 않았다.

## 4. 검증

프로젝트 루트에서 PowerShell:

```powershell
$env:PYTHONPATH = "src;."
python -m tests.test_api
python -m tests.test_db_service
python -m tests.test_full_game
python -m pytest tests/voice -q
```

실행 환경에서 Router/Schema 검사, SQLite 호환 어댑터 DB 검사, 테스트용 AI·음성으로 15턴 및 롤백/재시도 검사, 원본 모델 4개 로딩 및 A/B `/score` 요청, 기존 음성 테스트 142개 통과(2개 건너뜀)를 확인했다. 모델 역직렬화 시 XGBoost 버전 경고가 있었으나 예측은 성공했다. 실제 PostgreSQL 제약·행 잠금/동시성, 실제 OpenAI STT/TTS/LLM, Perso, Streamlit 브라우저 화면은 검증하지 못했다. 운영 배포 전 실환경 테스트 및 보안 조치가 필요하다.
