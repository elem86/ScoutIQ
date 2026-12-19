# Recruitment templates and saved searches (v1)

## Install

On `feature/advanced-recruitment`, extract the package at the repository root, then run:

```powershell
python scripts/install_recruitment_templates.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py --server.address 127.0.0.1
```

The installer inserts imports and two hooks in `src/scoutiq_criteria_ui.py` only, makes a backup outside the repository, and is idempotent. It refuses unrecognized or partial integrations. It does not touch signed report evidence, the similarity engine, player data or historical analysis.

## Usage

1. Open **Recruitment search → Recruitment templates & saved searches**.
2. Choose one of nine built-in templates and click **Load built-in template**. This populates the existing search controls, which remain editable. Built-ins work without PostgreSQL.
3. To persist a search, enable **Enable saved searches (local PostgreSQL)** and click **Initialize saved search storage** once. This uses the same connection settings as watchlists (`PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` via environment/libpq). If needed, set the password in the same PowerShell session using the existing watchlist setup procedure. Never put credentials in source or commit them.
4. Configure the search. Open **Save current search** below the filters, before the results. Choose season behavior, name it, and save. Zero-result searches may be saved too.
5. Load a saved search from the top panel. Change its controls and save as a new search or explicitly confirm replacing the selected saved search's settings. Rename, duplicate and delete are also available. Delete requires confirmation for that specific entry.
6. Reload the app to verify persistence. Enable saved searches again if the session was reset. Existing result inspection and watchlist buttons are unchanged.

## Semantics

- A **saved search** pins the exact selected season. A **reusable template** resolves the latest available season for its recorded position at load time. Both save the selected candidate competitions, minute threshold, maximum age (or no limit), ended-career exclusion, distinct-player setting, result count, search mode, mandatory requirements, ranking statistic/direction, criteria-fit option and weighted preferences including target bands.
- Built-in templates select all currently covered competitions at load time. Their priorities and age thresholds are illustrative, not fitted or validated. They do not estimate ability or potential.
- Loading is all-or-nothing: missing role, season, competition or metric prevents loading; no silent substitutions. The user may adjust the current controls and save a new search. A metric can be available but have too few finite benchmark peers; existing search warnings and missing-evidence rules still apply.
- The search is recomputed, not a frozen snapshot of candidates. Results may change with updated data. Candidate filters do not alter the fixed same-role/same-season all-league benchmark. No minimum-age filter is added; the existing page supports maximum age only.
- Data is stored as versioned JSONB in `scoutiq_recruitment.search_templates`, separate from watchlists and analytical tables. Names are case-insensitively unique. Initialization is additive. No player records, result tables, credentials, or local database dumps are stored in the package.
- Local single-user design; no authentication or multi-user isolation. The app does not require database access for ordinary recruitment search.

## Acceptance

Test all three search modes, target preferences, exact filter reload, fixed vs latest season, rename/duplicate/update/delete, persistence across restart, duplicate-name rejection, zero results, database unavailable fallback, and watchlist integration. Confirm the existing ranking order and benchmark counts match before and after saving/reloading an unchanged search. Run all regression tests. Live PostgreSQL and Streamlit acceptance must be performed locally.
