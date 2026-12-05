# ScoutIQ v4.2 — Persistent recruitment watchlists (preview)

Branch: `feature/player-watchlists`, created from `develop` after merging v4.1.

## Setup (Windows PowerShell, existing project virtual environment)

1. Start the local PostgreSQL service and ensure the existing `scoutiq` database is available. No analytics import is necessary. The connection user needs permission to create the separate recruitment schema/tables on first initialization and CRUD privileges thereafter.
2. If necessary, install the driver: `python -m pip install "psycopg[binary]"`.
3. Set the following values to your local connection details (defaults shown). If using password authentication, prompt for the password rather than typing it into a command or a file. Alternatively use a properly protected libpq password file.

```powershell
$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGDATABASE = 'scoutiq'
$env:PGUSER = 'postgres'
$env:PGPASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'PostgreSQL password' -AsSecureString)).Password
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py --server.address 127.0.0.1
```

The password is available to processes launched from this PowerShell session; it is not saved by the application. Do not commit credentials or password files. Remove it with `Remove-Item Env:PGPASSWORD` after stopping Streamlit. Do not use `0.0.0.0` for this write-enabled, unauthenticated local preview; it is a single-user workspace, not a multi-user production service.

4. In the sidebar, choose **Watchlists**. Expand **Database setup** and click **Initialize watchlist tables** once. The SQL migration is idempotent and creates `scoutiq_recruitment.watchlists` and `scoutiq_recruitment.entries`. It never changes the `scoutiq` analytical schema. Subsequent app restarts reuse the existing tables.
5. Create a watchlist. Save a profile directly from Explorer, Profile, Similar Players, Comparison, or via the Watchlists page. The save buttons route to Watchlists with the selected four-part profile pending; select the destination and click Save to active watchlist.

## Design

- Unique profile key per list: competition, season, player ID and recorded position. Different seasons, positions and competitions are separate entries. The same exact profile may belong to multiple watchlists.
- Every recorded mapped positive-minute position can be saved (ML readiness is not required). The list stores name/club/minute snapshots for readability. Full profile and comparison resolve the exact key in current artifacts; missing keys remain saved, with navigation disabled rather than substituting another record.
- Duplicate saves preserve existing notes/status. Priority (Low/Normal/High) and evaluation status are editable. Deleting a list cascades to its entries; explicit confirmation is required in the UI for deletion and removal.
- Same-position pairs open the existing comparison view, including historical and low-minute profiles. The pinned pair bypasses the discovery minute filter. Clear the pinned pair to return to manual selection.
- Uses short parameterized SQL transactions, not cached writes. Database connection is lazy and only needed on the Watchlists page. If PostgreSQL is unavailable, the existing five pages remain usable. The analytics engine, files and feature definitions are unchanged.
- No authentication, multi-user isolation, full audit log, or migration framework in this local MVP. Name uniqueness is case-insensitive. Notes are not a substitute for independent scouting validation. Keep player data, notes and credentials private until usage rights are resolved.

## Validation

Offline test suite: 77 existing tests and 13 new contract tests. The PostgreSQL smoke test is opt-in and skipped by default. It creates a uniquely named synthetic watchlist, tests real CRUD, duplicate prevention, fresh-connection persistence and cascade deletion, and removes that test list in a finally block. It initializes the schema if necessary; do not point it at a production database.

With the same PostgreSQL connection environment configured, run:

```powershell
$env:SCOUTIQ_WATCHLIST_DB_TEST = '1'
python -m unittest discover -s tests -p "test_scoutiq_watchlists.py" -v
Remove-Item Env:SCOUTIQ_WATCHLIST_DB_TEST
```

Expected: 14 tests pass if database setup is correct. The complete suite normally reports 91 tests run, OK (skipped=1); 90 pass. The live test was not run in the authoring environment, which has no PostgreSQL or psycopg. Streamlit was also unavailable there, so browser interactions require local acceptance.

### Local acceptance checklist

- Initialize schema; create two lists and rename one.
- From Player Profile, save a non-ML-ready position (e.g., McKennie's AM or Winger profile).
- Save another same-position profile, from Explorer or Similar Players; verify exact historical roles and minutes.
- Attempt duplicate save; existing notes/status remain unchanged. Save another position or season of the same player; it is a distinct entry.
- Edit priority, status and notes; stop Streamlit, restart it and confirm persistence.
- Open a saved profile, then compare two same-position saved profiles directly. Clear the pinned pair and verify normal comparison still works.
- Remove a test entry and delete a test watchlist; other watchlists remain intact.
- Repeat a known similarity search and a regular limited-minute comparison; both must be unchanged.
- Verify the core pages are usable if the database is unavailable.

Only commit source, tests, SQL and docs. No generated database dumps, notes, raw/processed data, credentials or player-level notebook outputs. Independent scouting validation and licensing remain deferred/unresolved.

### Watchlist count refresh fix
The active-watchlist dropdown displays names only, keyed by the existing database IDs.
Mutable entry counts are shown separately below the selector from a fresh database
query on each rerun; the saved-profile heading uses the actual entries returned.
Successful additions/removals still request a rerun, and duplicate additions leave
existing notes unchanged. This avoids stale formatted selector labels without
changing the database schema or saved records. Offline UI regression tests simulate
saving, switching lists and duplicate saves; live browser verification is required.
