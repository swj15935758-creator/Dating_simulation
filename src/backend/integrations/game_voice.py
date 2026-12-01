from fastapi import HTTPException


class GameVoiceIntegration:
    def _settings(self):
        from ..core.voice_config import VoiceSettings
        settings = VoiceSettings()
        if settings.provider != 'openai' or not settings.openai_api_key:
            raise HTTPException(503, '실제 음성 API 설정이 필요합니다.')
        return settings

    def transcribe(self, audio, language):
        from ..core.voice_errors import VoiceMediaError
        try:
            from .voice.stt import STTEngine
            result = STTEngine(self._settings()).transcribe(audio, language)
            return {'text':result.text}
        except VoiceMediaError as exc:
            raise HTTPException(503 if exc.code == 'V008_STT_API_FAIL' else 422,
                                exc.spec.user_message or '음성 인식 실패') from exc
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, '음성 인식 모듈 실행 실패') from exc

    def synthesize(self, text, character, language, affinity):
        variant = character['personality_type'] + ('_M' if character['sex']=='male' else '_F')
        try:
            from .voice.tts import TTSEngine
            result = TTSEngine(self._settings()).synthesize(text, variant, language, affinity, cache=False)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, '음성 합성 실패') from exc
        if not result.ok or result.mime != 'audio/mpeg':
            raise HTTPException(502, '음성 합성 실패. 텍스트로 대화를 계속할 수 있습니다.')
        return result.audio
