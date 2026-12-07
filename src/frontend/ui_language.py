import re
from session import S

TEXT = {'호감도': 'Affection',
 '신뢰도': 'Trust',
 '로그아웃': 'Log out',
 '처리 중…': 'Processing…',
 '이미지 준비 영역': 'Image unavailable',
 '미디어 파일 준비 영역': 'Media unavailable',
 '아직 대화 기록이 없습니다.': 'No conversation history yet.',
 '다시 듣기': 'Replay',
 '미확정 요청이 있습니다. 동일 요청을 재시도합니다.': 'Your previous message is pending. Retry to send the same request.',
 '재시도': 'Retry',
 '취소 / 다시 녹음': 'Cancel / Record Again',
 '음성 인식에 실패했습니다. 다시 녹음하거나 직접 입력해 주세요.': 'Speech recognition failed. Record again or type your message.',
 '입력 내용 확인 및 수정': 'Review and Edit Your Message',
 '확인 / 전송': 'Confirm / Send',
 '오프닝 대사를 생성하지 못했습니다. 대화 시작 전 다시 시도해 주세요.': 'The opening dialogue could not be generated. Please try again '
                                            'before starting.',
 '오프닝 재시도': 'Retry Opening',
 '이전 대화': 'Previous Conversations',
 '모든 대화가 완료되었습니다.': 'All conversations are complete.',
 '결과 보기': 'View Results',
 '다음 에피소드': 'Next Episode',
 '대화는 1자 이상 200자 이하로 입력해 주세요.': 'Enter a message between 1 and 200 characters.',
 '다음 EP 보기': 'Continue to Next Episode',
 '나의 대화 유형을 분석하고 있습니다...': 'Analyzing your conversation style…',
 '대화 유형 분석 재시도': 'Retry Conversation Analysis',
 '대화 유형 분석 결과를 불러오지 못했습니다. 기존 점수와 엔딩은 유지됩니다.': 'Could not load the conversation analysis. Your scores and '
                                               'ending remain unchanged.',
 '엔딩 이미지가 준비되지 않았습니다.': 'Ending image unavailable.',
 '최종 평균': 'Final Average',
 '플레이 상세': 'Game Details',
 '캐릭터 선택': 'Character Selection',
 '미완료 게임 · 대화 유형 분석 미제공': 'Incomplete game · Conversation analysis unavailable',
 '**나의 대화 유형**': '**My Conversation Style**',
 '해당 게임에서 관찰된 대화 패턴이며 실제 성격 진단이 아닙니다.': 'Based on in-game conversation patterns, not a personality '
                                        'assessment.',
 '대화 유형 분석 미생성 · 상세 화면에서 재시도할 수 있습니다.': 'Conversation analysis unavailable. You can retry from the details '
                                        'page.',
 '전적 요약': 'Play History',
 '플레이어': 'Player',
 '최근 캐릭터': 'Last Played Character',
 '총 플레이 수': 'Total Games',
 '연인 비율': 'Romance Ending Rate',
 '평균 호감도': 'Average Affection',
 '평균 신뢰도': 'Average Trust',
 '최근 플레이 기록': 'Recent Games',
 '저장된 완료 게임이 없습니다.': 'No completed games found.',
 '마우스 휠 또는 스크롤바로 이전 기록을 확인하세요.': 'Scroll to view earlier games.',
 '일시': 'Date',
 '캐릭터': 'Character',
 '언어': 'Language',
 '엔딩': 'Ending',
 '상세': 'Details',
 '한국어': 'Korean',
 '영어': 'English',
 '미확인': 'Unknown',
 '보기': 'View',
 '돌아가기': 'Back',
 '남': 'M',
 '여': 'F',
 '점': ' pts',
 '회': ' games',
 '진행 중': 'In Progress',
 '별도로 저장된 분석 설명이 없습니다.': 'No separate analysis description is available.',
 '대화 유형 분석': 'Conversation Style Analysis',
 '턴': 'Turn',
 '점수': 'Score',
 '지표': 'Metric',
 '없음': 'None',
 '해당 기록이 없습니다.': 'No matching records.',
 '미완료 게임 · 분석 미제공': 'Incomplete game · Analysis unavailable',
 '분석 재시도': 'Retry Analysis',
 '분석 결과가 없습니다. 재시도할 수 있습니다.': 'No analysis results. You can retry.',
 '턴별 호감도·신뢰도 변화': 'Affection and Trust by Turn',
 'EP1: 1~5턴 / EP2: 6~10턴 / EP3: 11~15턴': 'EP1: Turns 1–5 / EP2: Turns 6–10 / EP3: Turns 11–15',
 '대화 기록을 불러올 수 없거나 저장된 턴이 없습니다.': 'Conversation history could not be loaded or no turns have been saved.',
 '나의 대화 유형 닫기': 'Hide My Conversation Style',
 '나의 대화 유형 보기': 'View My Conversation Style',
 '전체 대화 기록 닫기': 'Hide Full Conversation',
 '전체 대화 기록 보기': 'View Full Conversation',
 '전체 대화 기록': 'Full Conversation History',
 'AI 대화 분석': 'AI Conversation Analysis',
 '완료 게임이 없습니다.': 'No completed games yet.',
 '분석 특징값이 저장된 게임이 부족합니다.': 'Not enough games with saved analysis data.',
 '대화 성향 분석': 'Conversation Style Analysis',
 '상대 취향에 관해 질문해 보세요.': 'Ask about the other person’s preferences.',
 '상대의 말에 공감하거나 확인해 보세요.': 'Acknowledge or empathize with what the other person says.',
 '후속 질문으로 관심을 표현해 보세요.': 'Show interest by asking follow-up questions.',
 '자신의 생각을 솔직히 전달해 보세요.': 'Express your thoughts honestly.',
 '직전 대화의 주제를 이어 가 보세요.': 'Build on the previous topic of conversation.',
 '상대가 불편해하는 주제를 존중해 보세요.': 'Respect topics the other person finds uncomfortable.',
 '### 전체 플레이 종합 분석 (LLM)': '### Overall Conversation Analysis (LLM)',
 '종합 분석 다시 생성': 'Regenerate Analysis',
 '전체 플레이 종합 분석 생성': 'Generate Overall Analysis',
 '개별 분석 문구는 최근 50건까지 반영하며, 지표 자체는 전체 완료 게임을 집계합니다.': 'Up to 50 recent individual analyses are included; '
                                                     'metrics cover all completed games.',
 '종합 분석 결과가 없습니다. 다시 생성할 수 있습니다.': 'No overall analysis results. You can generate them again.',
 '캐릭터별 전적': 'Results by Character',
 '플레이 수': 'Games Played',
 '선호도 반영': 'Preference Match',
 '공감': 'Empathy',
 '관심': 'Interest',
 '진정성': 'Sincerity',
 '맥락 이해': 'Context',
 '비선호 회피': 'Respect Boundaries',
 '연인': 'Lovers',
 '썸': 'Romantic Interest',
 '친구': 'Friends',
 '남남': 'Strangers',
 '서로를 향한 마음은, 마침내 사랑이 되었습니다.': 'Your feelings for each other have finally become love.',
 '아직 이름 붙이지 못한 설렘, 두 사람의 이야기는 계속됩니다.': 'There is a spark neither of you has named yet. Your story continues.',
 '사랑은 아니었지만, 서로에게 소중한 인연으로 남았습니다.': 'It was not romance, but you found a meaningful friendship.',
 '같은 순간을 함께했지만, 서로 다른 내일을 향해 걸어갑니다.': 'You shared a moment, but now you head toward different futures.'}

NAMES = {'한서윤': 'Han Seo-yun', '한서준': 'Han Seo-jun',
         '윤아린': 'Yoon A-rin', '윤도현': 'Yoon Do-hyun'}
ENDINGS = {'연인 엔딩': 'Lovers', '썸 엔딩': 'Romantic Interest',
           '친구 엔딩': 'Friends', '남남 엔딩': 'Strangers',
           'lover': 'Lovers', 'flirting': 'Romantic Interest',
           'friend': 'Friends', 'stranger': 'Strangers'}

def english():
    return (S.get('language', 'ko') == 'en'
            and S.get('ui', {}).get('page') not in {'start', 'login', 'signup'})

def tr(korean, translation=None):
    if not english():
        return korean
    return translation if translation is not None else TEXT.get(korean, korean)

def character_name(g):
    name = g.get('character_name') or g.get('name') or '—'
    return NAMES.get(name, name) if english() else name

def ending_label(value):
    return ENDINGS.get(value, value) if english() else value

def scene_text(g, key):
    return g.get(key + '_en', g.get(key, '')) if english() else g.get(key, '')

def display_user_type(g):
    value = g.get('user_type') or ''
    if not english() or not re.search(r'[가-힣ㄱ-ㅎㅏ-ㅣ]', value):
        return value
    from ui_actions import act, call, gamepath
    cache = S.setdefault('user_type_display_cache', {})
    key = (str(g['game_id']), value, 'en')
    if key not in cache:
        ok, result = act(lambda: call('GET', gamepath(g) + '/analysis/display'))
        if not ok or not isinstance(result, dict) or not result.get('user_type'):
            return 'English analysis unavailable. Please reopen this page to retry.'
        if len(cache) >= 100:
            cache.pop(next(iter(cache)))
        cache[key] = result['user_type']
    return cache[key]


ERROR_TEXT = {
    '서버 연결 또는 응답 시간 오류입니다. 같은 요청을 다시 시도해 주세요.': 'Connection or response timeout. Please retry the same request.',
    '로그인 정보를 확인해 주세요.': 'Please check your login details.',
    '중복 또는 상태 충돌입니다. 서버 상태를 확인해 주세요.': 'The request conflicts with the current server state. Please refresh or retry.',
    '음성 응답 형식 오류': 'Invalid audio response format.',
    '서버 JSON 응답 형식 오류': 'Invalid server response format.',
    '미리보기 세션입니다. 로그아웃 후 실제 계정으로 로그인하세요.': 'This is a preview session. Log out and sign in with a real account.',
    '분석용 한국어 번역에 실패했습니다. 같은 발언으로 다시 시도해 주세요.': 'Conversation analysis translation failed. Please retry the same message.',
    '음성 생성 실패: 자막으로 진행하세요.': 'Voice generation failed. You can continue using the text dialogue.',
    '게임을 찾을 수 없습니다.': 'Game not found.',
    '캐릭터 정보가 없습니다.': 'Character information unavailable.',
    '대화를 입력하세요.': 'Enter a message.',
    '전체 플레이 종합 분석을 생성하지 못했습니다. 다시 시도해 주세요.': 'Could not generate the overall analysis. Please retry.',
    '전체 플레이 종합 분석 결과가 없습니다.': 'No overall analysis results.',
    '분석 결과 없음': 'No analysis results.',
    '에피소드 시작 대사 없음': 'Opening dialogue unavailable.',
    '대화 없음': 'Conversation unavailable.',
    '가입 정보 또는 동의를 확인하세요.': 'Please check your registration details and consent.',
    '미리보기에서는 실제 NPC 음성 합성을 지원하지 않습니다.': 'NPC voice synthesis is unavailable in preview mode.',
}

def error_text(message):
    if not english():
        return message
    if message in ERROR_TEXT:
        return ERROR_TEXT[message]
    if not re.search(r'[가-힣ㄱ-ㅎㅏ-ㅣ]', message):
        return message
    status = re.search(r'HTTP \d+', message)
    return 'The request could not be completed. Please retry.' + (f' ({status.group()})' if status else '')


TEXT.update({
    '종합점수': 'Overall Score', '평균 종합점수': 'Average Overall Score', '분석': 'Analysis',
    '회차': 'Game', '플레이 회차': 'Game Number', '점수 (100점 만점)': 'Score (out of 100)',
    '게임별 호감도·신뢰도 변화': 'Affection and Trust by Game',
    '오래된 게임부터 · 각 게임의 최종 점수': 'Oldest first · Final scores for each game',
    '분석 보기': 'View Analysis', '전체 분석으로 돌아가기': 'Back to Overall Analysis',
    '전체 플레이 종합 분석': 'Overall Conversation Analysis', '종합 분석 생성': 'Generate Analysis',
    '저장된 대화 분석 데이터가 부족합니다.': 'Not enough saved conversation analysis data.',
    '잘한 대화': 'Conversation Strengths', '개선할 대화': 'Areas for Improvement',
    '게임 내 상대적인 평가이며 실제 성격 진단이 아닙니다.': 'Relative in-game evaluation, not a personality assessment.',
    '상대의 취향을 잘 반영해요.': 'You take the other person’s preferences into account.',
    '상대의 감정에 잘 공감해요.': 'You respond empathetically to the other person’s feelings.',
    '상대에게 관심을 잘 표현해요.': 'You express interest in the other person.',
    '자신의 생각을 솔직하게 표현해요.': 'You express your thoughts honestly.',
    '대화 흐름을 잘 이어가요.': 'You keep the conversation flowing.',
    '상대가 불편한 주제를 존중해요.': 'You respect the other person’s boundaries.',
})


def display_score(value):
    from history_metrics import score_label
    label = score_label(value)
    return label.removesuffix('점') if english() else label
