# Historical player analysis — v1.1

Branch: `feature/historical-player-analysis`. This is a read-only, additive update for the accepted visual-analysis version of ScoutIQ. Extract the archive into the repository root, then run:

```powershell
python scripts/install_historical_analysis.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer adds only an import and a call in `full_profile`, after the existing recorded-position usage panel. It preserves existing app code, creates an external temporary backup, and refuses unrecognized/partial integration. Re-running is safe. No new dependency, database write, model fitting, report generation, or changes to signed evidence modules are required.

## v1.1 — Multi-metric development charts

For an existing v1 installation, extract the v1.1 patch into the repository root and overwrite the two historical modules and this document. No installer is required; restart Streamlit. The patch does not include or modify `streamlit_app_v4.py` or signed evidence modules.

- All one to six selected metrics appear automatically in both charts. The single-metric plot selector has been removed.
- Raw metrics with the same units share an axis. Different units (per 90, percentage, season totals) appear in separate panels within the raw chart. The optional **Separate raw metric scales** checkbox gives every raw metric its own panel for readability when scales differ substantially. Values are not normalized or rescaled.
- All numeric percentiles share a 0–100 axis. Colors identify metrics consistently in both charts; line styles and markers distinguish competitions. Legend clicks toggle all competition traces of the chosen metric in that chart. Full-width stacked charts give the legend and multiple lines more room.
- Missing seasons and values remain gaps; exact competition-season-role evidence, benchmarks, tables and comparisons are unchanged. PNG export remains available.
- v1.1 validation: 9 new tests passed, all 24 historical tests passed, reconstructed full suite 269 tests (268 passed, 1 opt-in live PostgreSQL test skipped). Actual local Streamlit and player data are not available here; browser acceptance is required. Exact local custom similarity code and tests are not included in the reconstructed suite.

## Data and interpretation

- Uses the existing descriptive catalogue, consolidated four-key raw position data and `observed_position_foundation.parquet` via the current cached loaders. All positive-minute usage buckets for the selected player ID are included, including unknown-only seasons. No name-based identity joins.
- Timeline and position bars are competition-season specific. Winger and former Wide midfielder buckets are combined; unclassified substitute minutes are retained. Totals come from the usage source, not ML profiles. Matched mapped usage/catalogue minutes must agree. Missing mapped catalogue rows are flagged; their usage minutes remain visible. Club labels are available last observed role clubs, not all clubs or a transfer history. Age confidence is retained; missing ages are unknown.
- Statistical evolution uses the exact same role across seasons and preserves separate competition rows. Metric definitions are the existing descriptive registry. Per-90 metrics use positional minutes; percentages use the existing attempt thresholds. Display minutes default to 450 and can be reduced to 1. Peer benchmarks are independent of that filter: same role, same season, all covered competitions, >=900 minutes and >=10 finite peers per metric. Numeric midranks are not quality grades. Missing values are not zero. Chart lines are separate by competition and do not bridge absent seasons. Season comparisons use two exact keys for different seasons of the same role; changes are signed later minus earlier, not league-adjusted or predictions.
- Archetypes and warnings are the existing catalogue assignments, including descriptive-only rows without assignments. The historical profile link uses existing navigation. No new clustering or assignment is performed. All available seasons are shown, including later seasons than the selected profile; this is not a point-in-time backtest.
- The panel is opt-in per profile to avoid eager history computation on every profile view. Chart PNG export uses the existing Plotly toolbar. Match logs, recent form, rolling statistics and consistency are intentionally deferred to v2. No player data or exported reports are included in this archive.

## Local acceptance

1. Open a multi-season player (e.g. Weston McKennie), enable Career history & seasonal development.
2. Check seasons, competitions, ages and minute totals against existing recorded-position breakdowns. Check Winger consolidation and unclassified minutes.
3. Toggle minutes/share; each share bar should sum to 100% (within display rounding).
4. Select a role and several metrics. Check raw values and percentiles against existing extended report for the same exact profile, default all-league benchmark. Check minimum-minute filter does not change retained percentiles.
5. Compare two seasons; check signed raw and percentile-point changes. Check cross-competition caution and missing values.
6. Inspect archetypes and warnings, including descriptive-only profiles. Open a historical profile; verify exact season/competition/role.
7. Test a one-season player and a low-minute role. Verify charts and reports from previous versions, watchlists, custom weights, portrait-free layout and PDF exports still work.
8. Run the full local test suite. Do not commit source data, local credentials or player-level outputs.

Build verification: 15 new synthetic tests pass. Reconstructed archive-based suite: 260 tests run, 259 pass, 1 opt-in live PostgreSQL test skipped. The exact local custom similarity implementation and its tests were not available as a standalone archive in this environment; installer preservation is covered with a synthetic custom-similarity hook. Streamlit and actual local data were unavailable in the build environment; local browser acceptance is required.
