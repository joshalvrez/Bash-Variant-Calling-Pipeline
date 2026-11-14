-- q5: each run's vcf location (built from run's folder) and its checksum
SELECT
    r.run_id,
    r.folder || '/cohort.filtered.vcf.gz' AS file,
    o.sha256
FROM runs AS r
JOIN outputs AS o ON o.run_id = r.run_id AND o.path = 'cohort.filtered.vcf.gz';
