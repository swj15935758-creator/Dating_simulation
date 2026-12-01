-- get_character_by_type_and_sex.sql
-- 성격 유형 및 성별 기준 캐릭터 조회

SELECT character_id, personality_type, name, sex
FROM characters
WHERE personality_type = %s
    AND sex = %s;
