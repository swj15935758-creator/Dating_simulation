-- get_characters_by_type.sql
-- A/B 성격 유형별 캐릭터 목록 조회

SELECT character_id, personality_type, name, sex
FROM characters
WHERE personality_type = %s
ORDER BY sex;
