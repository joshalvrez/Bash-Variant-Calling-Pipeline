#!/usr/bin/env python3
# load.py: puts run folders of weeks 4-6 into sqlite database
#
#   python3 db/load.py runs.db db/variant-call-cohort.tsv <run folder> [<run folder> ...]
#
# each run goes in whole or not at all; run already loaded --> skipped
import csv
import json
import os
import sqlite3
import sys

# metadata columns that go into samples
SAMPLE_COLUMNS = ["sex", "population", "family", "father", "mother", "phenotype", "is_synthetic_phenotype"]


def read_tsv(path):
    # reads tab-separated file into list of dicts; skips "#" note lines
    with open(path, newline="") as f:
        lines = [line for line in f if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def empty_to_none(value):
    # empty cell in file --> NULL in database
    return value if value not in ("", None) else None


def load_metadata(con, path):
    # one samples row per line of metadata file; values copied as written
    with con:
        for row in read_tsv(path):
            values = [row["sample_id"]] + [empty_to_none(row.get(c)) for c in SAMPLE_COLUMNS]
            # second load: sample already there --> nothing changes
            con.execute(
                "INSERT INTO samples (sample_id, " + ", ".join(SAMPLE_COLUMNS) + ") "
                "VALUES (?" + ", ?" * len(SAMPLE_COLUMNS) + ") "
                "ON CONFLICT (sample_id) DO NOTHING",
                values,
            )


def pipeline_id(con, p):
    # finds this pipeline version, or adds it if new
    key = (p["name"], p["version"], p["implementation"])
    row = con.execute(
        "SELECT pipeline_id FROM pipelines WHERE name = ? AND version = ? AND implementation = ?", key
    ).fetchone()
    if row:
        return row[0]
    return con.execute(
        "INSERT INTO pipelines (name, version, implementation) VALUES (?, ?, ?)", key
    ).lastrowid


def load_run(con, folder):
    # reads run's three files
    with open(os.path.join(folder, "manifest.json")) as f:
        m = json.load(f)
    run_id = m["pipeline"]["run_id"]

    # loading twice changes nothing: run already there --> skipped
    if con.execute("SELECT 1 FROM runs WHERE run_id = ?", (run_id,)).fetchone():
        print(f"{folder}: run {run_id} already loaded, skipped")
        return

    samples = read_tsv(os.path.join(folder, "samples.tsv"))
    variants = read_tsv(os.path.join(folder, "variants.tsv"))
    params = m.get("params", {})
    platform = m.get("platform", {})
    # library_type is in manifest's samples, not samples.tsv
    library = {s["sample_id"]: s.get("library_type") for s in m.get("samples", [])}

    # with con: commits at end; anything fails --> undoes whole run
    with con:
        pid = pipeline_id(con, m["pipeline"])

        con.execute(
            "INSERT INTO runs (run_id, pipeline_id, started_at, finished_at, exit_status, platform,"
            " executor, samplesheet, reference, region, folder) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id, pid,
                m["pipeline"].get("started_at"), m["pipeline"].get("finished_at"),
                m["pipeline"].get("exit_status"),
                platform.get("kind"), platform.get("executor"),
                params.get("samplesheet"), params.get("ref"), params.get("region"),
                os.path.abspath(folder),
            ),
        )

        for s in samples:
            # sample not in metadata (smoke samples) --> empty samples row
            con.execute(
                "INSERT INTO samples (sample_id) VALUES (?) ON CONFLICT (sample_id) DO NOTHING",
                (s["sample_id"],),
            )
            # plain INSERT: sample listed twice breaks key --> whole run undone
            con.execute(
                "INSERT INTO run_samples (run_id, sample_id, condition, library_type) VALUES (?, ?, ?, ?)",
                (run_id, s["sample_id"], empty_to_none(s.get("condition")), library.get(s["sample_id"])),
            )

        for v in variants:
            # qual is a number, unless file has "." for missing value
            qual = float(v["qual"]) if v.get("qual") not in ("", ".", None) else None
            con.execute(
                "INSERT INTO variants (run_id, chrom, pos, ref, alt, qual, filter) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (run_id, v["chrom"], int(v["pos"]), v["ref"], v["alt"], qual, v.get("filter")),
            )

        for o in m.get("outputs", []):
            # manifest writes "sha256:<64 characters>"; keep the 64 characters
            con.execute(
                "INSERT INTO outputs (run_id, path, sha256) VALUES (?, ?, ?)",
                (run_id, o["path"], o["checksum"].split(":", 1)[-1]),
            )

    print(f"{folder}: run {run_id} loaded: {len(samples)} samples, {len(variants)} variants")


def main():
    if len(sys.argv) < 4:
        sys.exit("usage: python3 db/load.py <database> <metadata.tsv> <run folder> [<run folder> ...]")
    database, metadata, folders = sys.argv[1], sys.argv[2], sys.argv[3:]

    con = sqlite3.connect(database)
    # sqlite checks foreign keys only on connection that asks
    con.execute("PRAGMA foreign_keys = ON")

    load_metadata(con, metadata)

    failed = 0
    for folder in folders:
        try:
            load_run(con, folder)
        except (sqlite3.Error, OSError, KeyError, ValueError) as e:
            # with block already undid this run; say why and move to next
            print(f"{folder}: refused, nothing loaded: {e}", file=sys.stderr)
            failed += 1
    con.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
