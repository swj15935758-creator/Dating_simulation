# D03-5 음성 파이프라인·외부 API·미디어 설계서

## 1. 실시간 1턴 흐름 (사용자 ↔ NPC)
```
[UI] 녹음(st.audio_input, wav)
  └─ POST /api/voice/stt ─► audio_check(길이·무음) ─► STT ─► 환각필터·신뢰도
        └─ 후보 텍스트 ─► [UI] 사용자 수정·확정            ※ 텍스트 입력은 여기로 바로 합류
              └─ 대화 라우터(신의진) ─► LLM 분석(박세정)
                    └─ validate_analysis (최지연) ── 실패: 1회 재분석 → 점수 중단
                          └─ 점수 계산·DB 저장(박세정·성수경)
                    └─ NPC 응답 생성 ─► validate_npc_reply ── 위반: 재생성 → 안전 템플릿
  ◄─ POST /api/voice/tts (variant 목소리, 캐시) ── 실패: 텍스트만
[UI] 채팅 표시 + TTS 재생 (BGM·환경음은 duck_to 비율로 낮춤)
```

## 2. 사전 제작 흐름 (빌드 단계, 실시간 아님)
```
characters.json self_intro_ko ─► gen-intro(TTS) ─► assets/intro/{variant}/intro_ko.mp3
                                      └─ dub-intro --lang en ─► Perso(업로드→큐→번역→폴링) ─► intro_en
엔딩·소개 영상(mp4) 동일 흐름. 작업키 = sha(원본)+언어 → 중복 요청 차단, 실패 작업 자동 재요청 안 함
```

## 3. 장면 미디어 (요청서 5번 반영)
| EP | 장면 | 이미지 | 레이어 |
|---|---|---|---|
| EP1 | 카페 14:00 | ep1_cafe | 로파이 재즈 BGM, 사람 웅성임, 잔·에스프레소 소리 |
| EP2-1턴 | 영화관 퇴장 17:00 | 장르별 퇴장 장면 | **엔딩 크레딧(CASTING) 음악(장르별)**, 퇴장 인파 |
| EP2-2~5턴 | 공원 산책 | 노을 공원 | 새 소리, 사람 소리, 자갈 발소리 |
| EP3 | 펍 19:00 | ep3_pub | 신나는 인디 BGM, 건배·환호, 잔 부딪힘 + 엔딩 A/B/C stinger |
- EP2 포스터·크레딧 음악은 **NPC가 예매한 장르**로 선택 → EP1에서 저장한 선호 장르와 일치 여부가 점수(박세정)로 연결
- 실존 영화 포스터 사용 금지(가상 포스터 제작)

## 4. 모듈 구성
| 파일 | 역할 |
|---|---|
| `config.py` | 환경변수·임계값 |
| `errors.py` | 오류코드·안내문구·대체동작 |
| `audio_check.py` | 길이·무음 사전검사(비용 발생 전 차단) |
| `stt.py` / `tts.py` | OpenAI 연동, mock, 재시도·캐시 |
| `perso.py` | Perso 클라이언트·멱등 작업 저장소 |
| `characters.py` / `media.py` | variant 매핑, 장면·소개 미디어 선택·대체 |
| `validator.py` / `consistency.py` | AI-003, AI-011 |
| `router.py` | FastAPI 엔드포인트 |

## 5. DB 제안 (성수경 협의)
- `media_assets(asset_id, variant_id, episode, lang, kind, path_or_url, source, perso_project_seq, status, updated_at)`
- `memories`에 선호 키워드 저장 시 `category, value, polarity, confidence, source_turn` 필드 권장
- 음성 원본은 저장하지 않음(개인정보 최소수집), STT 확정 텍스트만 저장
