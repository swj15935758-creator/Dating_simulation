-- get_character_by_id.sql
-- UUID 기준 캐릭터 정보 조회 및 선택 검증

SELECT character_id, personality_type, name, sex
FROM characters
WHERE character_id = %s;
