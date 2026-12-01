# 음성·미디어 모듈 위치 (담당: 최지연, 브랜치 feature/voice-media)

| 위치 | 내용 |
|---|---|
| `src/backend/integrations/voice/` | 외부 API: `stt.py`(gpt-transcribe), `tts.py`(gpt-4o-mini-tts·감정 억양·음높이), `perso.py`(더빙), `retry.py` |
| `src/backend/services/voice/` | 내부 로직: `emotion.py`, `ko_numbers.py`(숫자 읽기), `audio_check.py`, `validator.py`, `media.py`, `characters.py`, `consistency.py` |
| `src/backend/routers/voice.py` | `router`(/api/voice/*, /api/media/*, /api/perso/*) · `speech_router`(POST /speech/transcribe, 프론트 ui07_audio 호환) · `synthesize_npc()`(/games/{id}/tts 에서 호출) |
| `src/backend/core/` | `voice_config.py`(환경변수), `voice_errors.py`, `voice_paths.py`, `data/characters.json` 등 |
| `src/frontend/assets/` | `bgm/ep1~3.mp3`, `characters/game/*_default.png`, `characters/scenes/`, `characters/{A_F..}/greeting_ko.mp3`, `intro/` |
| `src/tools/voice/` | 개발 도구: 평가(eval_*), 목소리 생성(gen_*), 장면 미리보기, 대화 시뮬레이터(`sim_app.py`, `sim/`) |
| `tests/voice/` | 테스트 (항상 mock, 실제 API 미호출) |

## 통합 (신의진 메인 앱)
```python
from backend.routers.voice import router as voice_router, speech_router
app.include_router(voice_router, prefix="/api")
app.include_router(speech_router)          # POST /speech/transcribe
```
`/games/{id}/tts`: DB에서 NPC 대사를 꺼낸 뒤 `synthesize_npc(text, "B_FEMALE", lang, affinity)` → `.audio`(mp3) 반환, `.ok=False`면 텍스트만 표시.

## 실행 (저장소 최상위에서)
```powershell
python -m pytest tests/voice -q
python -m streamlit run src/tools/voice/sim_app.py        # 점수 서버: src/backend/score/test_server
```
`.env`는 `src/.env`(팀 공통)를 읽습니다. 필요한 키: `OPENAI_API_KEY`, (선택) `PERSO_API_KEY`, `SCORE_API_URL=http://127.0.0.1:8765`.
