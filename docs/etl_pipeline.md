# ScoutIQ — Reusable ETL pipeline

Source: Openplay (`data-v0.1.0`), Noah Bair, https://github.com/nlbair/openplay. Provisional local research use; upstream permission is unresolved. The pipeline does not publish or redistribute any datasets.

## Setup

Extract the supplied files into the ScoutIQ repository root. Keep the existing `sql/01_create_schema.sql`, notebooks and `.gitignore`. Use the existing virtual environment.

```powershell
python -m pip install -r requirements-pipeline.txt
python -m pytest tests/test_pipeline.py -q
```

## Stages

```powershell
python run_pipeline.py --stage download
python run_pipeline.py --stage clean
python run_pipeline.py --stage verify --dbname scoutiq
```

The download stage verifies existing cached files against the provider's SHA-256 manifest and retrieves missing files. A mismatched existing file is never overwritten automatically. The clean stage regenerates the six local processed files using the same rules as notebook 02, with additional fail-fast checks. The verify stage uses a read-only transaction and compares counts, selected performance totals and each player-season's minutes and appearances with the existing database. This is reconciliation, not a byte-for-byte comparison of every column.

To run all three in one command:

```powershell
python run_pipeline.py --verify-db --dbname scoutiq
```

To demonstrate a complete rebuild, create an empty database `scoutiq_pipeline_test` in pgAdmin, then run:

```powershell
python run_pipeline.py --load-db --dbname scoutiq_pipeline_test
```

The loader uses the existing schema and PostgreSQL COPY in one transaction. It refuses to overwrite populated tables, rolls back on failure, and never drops databases or truncates tables. The password is requested interactively (or read from PGPASSWORD), not stored in source. Keep the original scoutiq database for analysis. Only run an import against an explicitly selected database.

The processed output directory is overwritten file by file when cleaning succeeds. Do not run the cleaner concurrently with another process using those files. Raw files are preserved. Keep data directories, secrets and local database backups out of Git. This is a pinned batch pipeline, not a live update service. Notebook 01–03 remain the record of the exploratory development process.

## Acceptance criteria

- Cached raw files pass checksums.
- Cleaning produces the same audited totals (628,578 match-player rows; 9,517 players; 21,528 matches; 32,560 profiles; 20,022 position-eligible profiles).
- Existing database verifies successfully (692,356 total rows across six tables).
- A separate empty database can be populated and reconciled by the same pipeline.
- Tests pass and no credentials or data files appear in GitHub Desktop changes.
