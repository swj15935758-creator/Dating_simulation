-- insert_perso_job.sql
-- Perso 사전 제작 작업 등록 (개발자용)
-- 파라미터: project_seq, media_seq, job_type

INSERT INTO perso_jobs (project_seq, media_seq, job_type)
VALUES (%s, %s, %s)
ON CONFLICT (project_seq, media_seq, job_type) DO NOTHING
RETURNING job_id, project_seq, media_seq, job_type;
