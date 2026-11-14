-- q6: per run, number of samples of each sex (empty for samples not in metadata)
SELECT
    rs.run_id,
    s.sex,
    COUNT(*) AS n_samples
FROM run_samples AS rs
JOIN samples AS s ON s.sample_id = rs.sample_id
GROUP BY rs.run_id, s.sex;
