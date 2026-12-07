# ScoutIQ — Shadow squads & recruitment planning

## Install

Stay on `feature/shadow-squads`, based on the team-statistical-profiles and pizza-chart merge. Extract the ZIP at the project root. Run:

```powershell
python install_shadow_squads.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer validates four observed integration hooks and parses the patched app before replacing it. It is idempotent, preserves line endings, and rejects partial or mismatched versions. Git Desktop can show the four changes to the main file. No existing models, notebooks, watchlists, or source data are overwritten. No new Python dependencies.

## First use and persistence

Start local PostgreSQL with the same `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` and libpq credentials used for Watchlists. Open **Shadow squads**, expand **Database setup**, and click **Initialize shadow squad table**. This creates a separate local `scoutiq_recruitment.shadow_squads` table via `sql/04_create_shadow_squads.sql`. Repeating setup is safe. No changes to existing tables. A JSONB scenario stores formation, slot assignments, notes and source-profile snapshots; optimistic revision checks prevent stale concurrent writes. Create, rename, duplicate and explicitly delete scenarios. Existing credentials are not stored by the app.

## Workflow

1. Create a scenario and select one of six formations (4-3-3, 4-2-3-1, 3-5-2, 4-4-2, 3-4-3, 4-1-4-1).
2. Use the pitch and **Edit formation slot** selector. Each of eleven slots supports first choice, backup and three recruitment alternatives. Slot priority and written requirements can be saved independently.
3. Pick a player from the catalogue, saved watchlists, or recorded club squad. The club pool reuses the team page's verified local fixture-scope loader; club minutes are shown for candidate selection. Assignment stores the exact competition/season/player/recorded-position profile and its snapshot. No player may occupy two assignments in a scenario, including historical profiles of the same person. Replace or remove the original assignment before moving the player. A club's recorded minutes are not the same as the full competition-season profile if transfers occurred.
4. Open assigned profiles or send two to five available same-role assignments to Advanced Player Comparison. Launch Recruitment Search with the selected role preselected; written requirements are not converted into automatic statistical filters. Existing search settings should be checked before running it.
5. Review depth and high-priority positions; unavailable profile snapshots are preserved but excluded from available depth. Change formation with explicit confirmation before dropping incompatible occupied/annotated slots, or duplicate a scenario to preserve the original. Shared slot IDs with the same role retain their assignments. No automatic reassignment or formation optimizer.
6. Export CSV (all 55 slot/tier combinations, including empty slots) or PNG pitch using the Plotly toolbar. No PDF export in this version. Data is local only, not publishable while source rights remain unresolved.

## Limits

Side-specific tactical slots use the nine recorded role groups (e.g., either full-back may be selected for LB/RB). No left/right-foot, side suitability, tactical compatibility, current contractual availability, market values, salaries or financial feasibility are inferred. The pitch is a formation diagram, not tracking data. Depth counts are assignments with matching local profiles, not talent or current transfer availability. Recruitment priorities and requirements are manual. No automatic first XI is inferred. Only a single selected scenario is edited at a time.

## Acceptance checks

- Create a scenario, fill a striker from catalogue, add a backup from a watchlist, and add a target from a club squad. Verify role restriction and exact season, player, position.
- Refresh the browser/restart Streamlit and confirm saved assignments/notes survive.
- Attempt assigning same player to a second slot or tier, including another season; expect a validation message. Remove or replace an assignment.
- Open player profile and comparison (at least two available assignments); launch recruitment search and verify the role.
- Try all six formations. Change with an occupied incompatible slot: confirm warning, cancel first, then duplicate and confirm. Shared compatible slots must survive.
- Check depth and priorities; duplicate and edit without altering original; verify CSV and pitch PNG.
- Confirm watchlists, team profiles, advanced comparison, PCA and pizza views still work.

21 standalone synthetic unit tests passed in the build environment. Python compilation and Plotly serialization for all six formations passed. Actual Streamlit, PyArrow and PostgreSQL integration cannot be exercised in the build environment; full regression and local UI/database acceptance are required before merge. Do not commit local data, generated exports, credentials or database backups.
