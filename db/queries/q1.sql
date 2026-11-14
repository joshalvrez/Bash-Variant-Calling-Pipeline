-- q1: what did i run? every run, oldest first; number of samples and minutes taken
SELECT
    r.run_id,
    p.implementation,
    r.platform,
    COUNT(rs.sample_id) AS n_samples,
    -- julianday() reads both time zones; one day = 24 * 60 minutes
    ROUND((julianday(r.finished_at) - julianday(r.started_at)) * 24 * 60, 1) AS minutes
FROM runs AS r
JOIN pipelines AS p ON p.pipeline_id = r.pipeline_id
LEFT JOIN run_samples AS rs ON rs.run_id = r.run_id
GROUP BY r.run_id
ORDER BY julianday(r.started_at);
