# ScoutIQ local Streamlit MVP — phase 1

Branch: `feature/streamlit-app`, created from updated `develop`, not `main`.
Extract the five files beside `run_pipeline.py`. Do not overwrite existing files without checking. The original similarity backend is a prerequisite, not replaced by this package.

In the existing virtual environment, from the project root:

```powershell
python -m pip install -r requirements-streamlit.txt
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open http://127.0.0.1:8501 if the browser does not open automatically. Stop with Ctrl+C. No notebook rerun is required if the validated artifacts are still present. The engine verifies source fingerprints on first load and on explicit reload. It is cached in memory for subsequent interactions. If artifacts change, reload and investigate failed hashes; never bypass them. The app does not write data or retrain models. All data stays local; do not expose the server publicly or publish screenshots containing player data pending licensing. Do not commit derived data, executed notebooks with player rows, or local secrets.

## Local smoke checks

1. Overview: 23,770 profiles, 10 roles for the existing snapshot; inspect season and position coverage.
2. Explorer: search a known player, inspect a season profile, verify club, minutes, warnings and standardized features. Try a nonmatching name.
3. Similar players: choose any of the Notebook 12 example reference profiles; leave defaults (2025/26, 900 minutes, exclude ended careers, no age/league restriction, top 10). Compare with the corresponding local example output. Inspect closest/largest features and per-feature explanation.
4. Toggle maximum age 22 and possible-age eligibility, candidate leagues, and minimum minutes. Ensure eligible count changes and fewer than requested is clearly reported. Try an empty pool.
5. Comparison: choose two different same-role profiles; verify distance and feature gaps. Select identical profiles and confirm the app prevents redundant comparison.
6. Reload artifacts using sidebar control. No unverified fallback. Confirm only the new source, requirements and docs are staged in Git.

## Scope and limitations

Four navigation pages; historical data only; no percentile/raw-stat player cards, radar charts, persistent shortlist, live data or external requests yet. The app intentionally uses the validated ML index instead of all database profiles. Distances are role-specific, not ability ratings. Manual football plausibility is informally inspected but not formally scored. Source licensing remains unresolved. UI runtime must be tested in the actual project environment before committing. No database/schema/model changes.
