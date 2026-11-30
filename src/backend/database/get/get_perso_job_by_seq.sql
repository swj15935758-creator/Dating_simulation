-- get_perso_job_by_seq.sql
-- 프로젝트, 미디어 및 작업 유형 기준 조회
-- 파라미터: project_seq, media_seq, job_type

SELECT job_id, project_seq, media_seq, job_type
FROM perso_jobs
WHERE project_seq = %s
    AND media_seq = %s
    AND job_type = %s;
