-- get_all_perso_jobs.sql
-- 전체 Perso 제작 작업 조회 (개발자용)

SELECT job_id, project_seq, media_seq, job_type
FROM perso_jobs
ORDER BY project_seq, media_seq, job_type, job_id;
