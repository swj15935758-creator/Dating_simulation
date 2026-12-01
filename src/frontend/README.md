# 단일 서버 통합판 안내

최신 실행 및 적용 절차는 프로젝트 최상위 `통합_적용안내.md`를 우선합니다. 아래는 이전 UI 교체판의 디자인 편집 참고 문서입니다.

# HEARTLINE 프론트엔드 전체 교체판 — 11/30

기존 11/30 분리형 UI를 기반으로 페이지별 CSS와 박스별 key를 추가했습니다. 팀 백엔드 파일, 모델, DB, pyproject.toml, uv.lock은 포함하거나 수정하지 않습니다. 시연용 계정/점수/대사는 없습니다.

## 적용 방법 (Mac / VS Code)
1. 실행 중인 Streamlit을 Ctrl+C로 종료합니다.
2. src 폴더의 기존 frontend 폴더를 src 밖의 안전한 위치로 백업합니다. 예: Finder에서 frontend를 프로젝트 밖에 복사하고, 원래 frontend는 삭제 대신 이름을 변경하여 src 밖으로 이동합니다. Git을 사용한다면 변경 파일도 별도 백업하세요.
3. 압축을 풀어 안의 frontend 폴더 자체를 src 안에 넣습니다. 기존 폴더와 병합하지 마세요. src/frontend/app.py가 있어야 합니다.
4. 백업의 assets 내부 이미지/음악/약관/소개문만 새 frontend/assets의 같은 위치로 복사합니다. 빈 약관 파일은 기존 확정 전문으로 교체합니다. 이전 Python/CSS 파일은 복사하지 마세요.
5. 기존 색상 설정은 이전 theme.json에서 필요한 값만 새 css/theme.json에 옮깁니다. 특히 새 layout 항목을 삭제하지 마세요. 이제 theme.json은 css 내부 하나만 사용합니다.
6. src 위치에서 `cd frontend` 후 `uv run --with-requirements requirements-ui.txt streamlit run app.py` 실행. 이미 frontend라면 cd 생략.

## 디자인 편집
- views/*.py: 화면 배치 순서, st.columns 비율, 위젯 위치.
- css/style.css: 공통 디자인. css/theme.json: 전체 색상, 이미지 경로, 일부 열 비율(layout).
- css/start.css, signup.css, login.css, character.css, game.css, transition.css, ending.css, history.css, history_detail.css: 현재 화면에서만 적용되는 디자인.
- css/game.css의 .hl-scene: 장면 높이. .hl-scene img: 인물 크기 및 위치. .st-key-game_dialogue, .st-key-game_input 등은 해당 박스만 수정.
- 각 CSS의 max-width, min-height, padding, margin, border-radius를 수정. 요소 좌우/상하 순서는 views 파일에서 변경. Streamlit CSS 선택자는 버전에 따라 달라질 수 있습니다.
- .streamlit/config.toml: Streamlit 위젯 기본 테마. 색상 변경 시 css/theme.json과 함께 조정.
- 장면별 배경/캐릭터/엔딩/BGM 경로는 css/theme.json 참조. 이미지 파일은 제공되지 않습니다.

## 실제 백엔드 연결
src/.env의 HEARTLINE_API_URL (기본 http://127.0.0.1:8000)을 사용합니다. 실제 팀 서버 실행 및 회원가입/로그인/게임 API가 필요합니다. score_server의 /score만으로는 실행할 수 없습니다. ui_api.py, ui_actions.py와 views의 호출 규격은 이전 제안 계약이며 팀 인증/서비스/라우터 확정 후 맞춰야 합니다. docs/API_BASE_1127.md와 docs/API_UPDATE_1130.md의 API 부분을 참조(11/30 우선); 해당 문서의 예전 설치 지시는 이 README로 대체합니다. Perso, DB, 분석, STT/TTS 서버 구현은 팀 백엔드 책임입니다.

## 검증
Python 25개 파일 구문 검사, CSS 테마 치환 키 검사, 압축 파일 검사. 실제 Streamlit 브라우저/서버/DB/음성 연동은 검증하지 않았습니다. 기존 기능을 유지하는 리팩터링이며 백엔드 API 구현을 새로 제공하지 않습니다.
