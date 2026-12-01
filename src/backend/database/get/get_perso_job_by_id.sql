-- get_perso_job_by_id.sql
-- UUID 기준 Perso 제작 작업 조회
-- 파라미터: job_id

SELECT job_id, project_seq, media_seq, job_type
FROM perso_jobs
WHERE job_id = %s;
