-- two dashes --> comments in SQL

CREATE TABLE pipelines (
    pipeline_id    INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    version        TEXT NOT NULL,
    implementation TEXT NOT NULL,
    UNIQUE (name, version, implementation)
);

CREATE TABLE runs (
    run_id       TEXT PRIMARY KEY,               -- manifest's pipeline.run_id; second copy --> refused
    pipeline_id  INTEGER NOT NULL REFERENCES pipelines (pipeline_id),
    started_at   TEXT,
    finished_at  TEXT,
    exit_status  TEXT,
    platform     TEXT,
    executor     TEXT,
    samplesheet  TEXT,
    reference    TEXT,
    region       TEXT,
    folder       TEXT NOT NULL
);

-- one row per sample: metadata file's columns; empty for smoke samples
CREATE TABLE samples (
    sample_id              TEXT PRIMARY KEY,
    sex                    TEXT,
    population             TEXT,
    family                 TEXT,
    father                 TEXT,
    mother                 TEXT,
    phenotype              TEXT,
    is_synthetic_phenotype TEXT
);

-- pair is key; sample twice in one run --> refused
CREATE TABLE run_samples (
    run_id       TEXT NOT NULL REFERENCES runs (run_id),
    sample_id    TEXT NOT NULL REFERENCES samples (sample_id),
    condition    TEXT,
    library_type TEXT,
    PRIMARY KEY (run_id, sample_id)
);

-- one row per line of run's variants.tsv
CREATE TABLE variants (
    run_id  TEXT NOT NULL REFERENCES runs (run_id),
    chrom   TEXT NOT NULL,
    pos     INTEGER NOT NULL,
    ref     TEXT NOT NULL,
    alt     TEXT NOT NULL,
    qual    REAL,
    filter  TEXT
);

-- one row per file in manifest's outputs
CREATE TABLE outputs (
    run_id  TEXT NOT NULL REFERENCES runs (run_id),
    path    TEXT NOT NULL,
    sha256  TEXT NOT NULL,
    PRIMARY KEY (run_id, path)
);
