# ScoutIQ v4.3 — Recruitment Search

## Install and run
Merge the accepted watchlist branch into `develop`, create `feature/custom-recruitment-search` from updated `develop`, then extract this package at the repository root. Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v` (106 tests in reconstructed package stack, one opt-in PostgreSQL test skipped). Launch `python -m streamlit run streamlit_app_v4.py` with the existing local PostgreSQL environment when using watchlists.

## Workflow
- Select a recorded positional group and one season. Filter competitions, minimum candidate minutes (1+), maximum season-start age (accepted age or conservative estimated upper bound), known ended careers and one result per player.
- Statistical leaderboard: choose a statistic, highest/lowest numeric values, and 10/20/50/100 results.
- Custom recruitment criteria: 1–8 percentile conditions, all required (AND). Select highest or lowest and a percentage for each. Rank qualifying profiles by a selected raw statistic or the equal-weight average of directional percentiles. This is a descriptive fit index, not an ability score or model distance. Each requirement contributes equally (repeating a requirement would increase its influence).
- Select an exact result to open its profile or save to an existing watchlist. The watchlist navigation uses the existing callbacks and four-part identity.

## Methodology
Metrics come from Notebook 16B's original 61-feature definitions, with goals, assists, xG, xA and combined G+A totals/rate added. Recalculate per-90s from positive-minute additive statistics where source counts are available, and use the original attempt minima (20 passes, 10 other relevant attempts) for benchmark percentages. Preserve missingness; no imputation or fabricated zeros. Merged Winger values use aggregated counts rather than averaging per-90s. Goalkeeping metrics are only offered for goalkeepers. A metric must have a finite value in the selected role/season to be offered.

Numeric percentiles use raw per-metric midranks from all five covered leagues in the same role and season with at least 900 minutes; a minimum of 10 finite peers is required. Candidate filters do not affect this benchmark. Top 10% means percentile >=90; bottom 10% means percentile <=10. Ties can affect counts. Missing percentiles do not pass a requirement. Leaderboards can show finite raw values even if a percentile cannot be calculated. For custom fit, lower-value requirements use 100 minus percentile. Filters precede ranking and optional player deduplication (keep best-ranked eligible competition profile, then higher minutes, then stable identity tie-break). No cross-season or cross-role pooling. This is recorded position per match, not in-match positional tracking.

## Acceptance checks
1. Top 10 and top 20 CMs by progressive passes/90; check numeric order.
2. Select top 10% progression AND top 20% recoveries; every row must meet both thresholds before rounding.
3. Select a lowest-value criterion (e.g. dispossessions); verify direction.
4. Lower the candidate minute floor to 1 or 400; verify limited samples can appear and benchmark peer counts stay fixed.
5. Change league/age filters and verify the candidates change, not the benchmark.
6. Try Winger and goalkeeper metrics; inspect missing/low-attempt rates and sample labels.
7. Open a result and save a result to an existing watchlist; restart and verify persistence.
8. Confirm unchanged Similar Players rankings and previous application behavior.

The new pure search module and UI do not write analytical artifacts, change the similarity engine or migrate PostgreSQL. Source rights unresolved; local research only, no public deployment or sharing player-level data. Browser, full real feature artifacts and live PostgreSQL were not available in the build environment. Local acceptance required. Independent scouting evaluation remains deferred.
