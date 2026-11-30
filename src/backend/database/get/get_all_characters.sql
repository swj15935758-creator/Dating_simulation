-- get_all_characters.sql
-- 전체 캐릭터 목록 조회

SELECT character_id, personality_type, name, sex
FROM characters
ORDER BY personality_type, sex;
