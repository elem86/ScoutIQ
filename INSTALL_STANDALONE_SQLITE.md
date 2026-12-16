# ScoutIQ standalone SQLite storage

Extract this ZIP into the existing project root on `feature/standalone-sqlite-storage` (after merging the report branch). Stop Streamlit first. Keep the original PostgreSQL service and your existing data intact until after migration verification.

1. `python install_standalone_sqlite.py --dry-run`
2. `python install_standalone_sqlite.py`
3. If you have saved PostgreSQL watchlists, shadow squads or searches, migrate BEFORE opening ScoutIQ or creating new SQLite records. Use the same PowerShell session and PG credentials that previously worked.
   - `python scripts/migrate_recruitment_workspace.py` (read-only preview counts)
   - `python scripts/migrate_recruitment_workspace.py --apply` (import once, into empty SQLite storage)
   - If the migration refuses because the target contains records, do not delete anything. Back up both databases and investigate. If there are no existing saved records, skip migration.
4. `python -m unittest discover -s tests -p "test_scoutiq_sqlite*.py" -v`
5. `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`
6. Close the app and stop PostgreSQL for the offline test (only if not needed by other applications). Clear PG variables or open a new terminal. Launch `python -m streamlit run streamlit_app_v4.py`.

Verify: existing records preserved; create/edit/delete temporary watchlist entries and notes, squad scenarios and saved searches; quick-add from player profile and recruitment results; restart Streamlit and confirm persistence. No initialization controls should remain. Check player profiles, comparisons, reports and PDF exports. Restart PostgreSQL afterwards if other workflows need it.

Default workspace file: `data/processed/scoutiq_workspace.sqlite` (ignored by Git). Optional `SCOUTIQ_WORKSPACE_DB` environment variable selects a different path. Do not commit the database or backups. The importer reads PostgreSQL using a read-only snapshot, preserves IDs, notes, timestamps, JSON and revisions, verifies row counts and foreign keys, and refuses repeat/nonempty imports. It does not migrate analytical tables or model files. The PostgreSQL connector and DDL remain for optional legacy migration and injected legacy tests. Runtime queries are adapted only for the existing store SQL; no user input becomes SQL. SQLite requires version 3.35+ and JSON support.

Installer patches eight existing files after checking anchors and parsing Python, preserves Windows line endings and backs up originals under ignored `data/processed/sqlite_install_backups/`. It does not modify report checkpoints or signed report source files. New files are additive. Full regression tests and live Streamlit/PG migration on your computer are required before merging. The local package was tested against temporary SQLite databases; there is no claim of a live PostgreSQL migration test here.
