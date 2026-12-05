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

## Phase 2 — profile and comparison UI

Replace `streamlit_app.py`, `src/scoutiq_app_support.py`, `tests/test_scoutiq_app_support.py`, `requirements-streamlit.txt`, and this documentation. Add `.streamlit/config.toml` (if you already customized it, merge the theme and local server settings rather than overwriting blindly). Reinstall the requirements, then rerun the command above. No ML files change. The full profile is available through the sidebar or an Open full profile button on the explorer and recommendation pages. Verify both new navigation links, a profile with <900 minutes, comparison of different seasons, readable league labels and the original recruitment results.

Percentiles: empirical midrank of the standardized (possibly clipped) numeric feature in the same position and season among index profiles with >=900 minutes, across all five competitions. Profile-level benchmark, not deduplicated player-level benchmark; selected profile may be in the cohort. More is not necessarily better (e.g., errors or dispossessions). No composite ability score, no reversed axes or changes to RMS. Each comparison player's percentiles use their own season. The table attempts exact registry-column matches in Notebook 06's original source feature table by (comp, season, player_id); unavailable values remain missing, and benchmark fields are identified as such. This is presentation-only, not a new model. Local runtime verification remains necessary.

## Optional portraits (local, disabled by absence)

Place approved image files in `data/processed/scoutiq_portraits/` (ignored data directory; confirm Git ignore). Create `portraits.csv` there with columns:

```csv
player_id,file,source_url,author,license,approved
```

One row per verified Openplay player ID. `file` is a relative PNG/JPEG/WebP path within the portrait directory; `source_url` is the original http(s) source, `author` is attribution, `license` is the verified reuse license, and `approved=true` is a human approval of both identity and rights. No example player image is bundled. Missing, ambiguous or unapproved entries fall back to initials. Do not use an FM UID as an Openplay ID; construct a crosswalk via name, birth date/year compatibility, and club history, then resolve ambiguous cases manually. Images must be licensed for the intended use, and credit requirements must be followed; local support is not a grant of permission. No automated downloads, scraping, or image requests in the app. Do not commit images or the identity mapping. Public deployment remains blocked by existing data-rights questions.

## Phase 3 — visual polish, before multi-position work

Replace the four files in the v3 ZIP from the repository root. The v2 requirements and `.streamlit/config.toml` remain unchanged. The similarity backend and its artifacts are not part of this update. No notebook reruns or database changes are necessary.

- Dark Plotly radar surfaces and larger axis labels, adjacent horizontal percentile charts, teal/orange player colors.
- Actual player names in comparison tables and chart legends, with season/competition and ID disambiguation when needed. Source feature values rounded to three decimals; numeric percentiles to one.
- Lower-is-usually-preferable guidance for explicitly identified adverse events (e.g. dispossessions and errors). Other metrics are context-dependent. Percentiles are not reversed and no ability score is introduced.
- Standardized values moved into advanced-statistics expanders. Compact recommendation table, full details on demand, side-by-side summary cards and sorted squared-distance contribution chart. The standardized comparison remains available under advanced statistics.
- Explicit caveat that archetypes describe historical cluster patterns, not every individual metric. A low current-season percentile can coexist with a higher-feature cluster label.
- Historical profile selection within the same player's observed career history. Existing profile keys and same-position comparison restriction are unchanged.
- Portrait support retained, but image acquisition and identity matching are deferred.

Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v` (26 tests expected) and `python -m streamlit run streamlit_app.py`. Check all five pages. In particular, compare two different players and two seasons of one player, inspect a profile with errors/dispossessions, change recommendation selection and verify the new contribution chart, and open another historical season. Confirm rankings, eligible counts, RMS distances and percentile values agree with v2 for identical inputs. Plotly figure objects and presentation helpers were tested on synthetic fixtures; live Streamlit and real-artifact regression checks remain local acceptance tasks. Keep all local player-level data out of commits.

After local acceptance, commit and push `feature/streamlit-app`, open a PR targeting `develop`, and merge after review. Start `feature/multi-position-profiles` from the updated `develop` for the read-only feasibility investigation. Do not merge into `main` or rebuild/overwrite the existing validated artifacts in the visual-polish branch. Multi-position profiles require match-level position attribution checks and new validation before any analytical integration.
