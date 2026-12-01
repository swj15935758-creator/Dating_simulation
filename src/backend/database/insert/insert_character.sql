-- insert_character.sql
-- 캐릭터 초기 데이터 등록 (개발자용)

INSERT INTO characters (personality_type, name, sex)
VALUES (%s, %s, %s)
RETURNING character_id, personality_type, name, sex;
