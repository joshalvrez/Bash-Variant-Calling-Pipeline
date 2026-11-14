-- q2: which runs included NA12878, and with what condition?
SELECT run_id, condition
FROM run_samples
WHERE sample_id = 'NA12878';
