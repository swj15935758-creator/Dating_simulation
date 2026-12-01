-- get_perso_jobs_by_type.sql
-- 작업 유형별 Perso 제작 작업 조회
-- 파라미터: job_type

SELECT job_id, project_seq, media_seq, job_type
FROM perso_jobs
WHERE job_type = %s
ORDER BY project_seq, media_seq, job_id;
