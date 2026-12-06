# Custom recruitment weights — v4.5 (phase 1)

Additive extension of Recruitment Search; use **Weighted recruitment fit**. No new packages, model fitting, database writes, or report regeneration. Existing leaderboard and custom requirement modes remain available.

1. Select the recorded role, season and candidate constraints (competitions, minutes, age and career status).
2. Add zero to eight mandatory percentile requirements, ANDed as before.
3. Choose one to eight distinct metrics, preferred direction and relative importance (1–10). Remove an unwanted metric rather than assigning zero importance.
4. Inspect ranked results, select a profile for its score breakdown, open or save the exact profile as usual.

The benchmark remains the same role and season across covered leagues, at least 900 positional minutes and 10 finite peers for each metric. Candidate filters do not change it. For percentile p, utility is p for higher, 100-p for lower, and 100 minus distance in percentile points to the nearest point of the chosen range for target (100 inside). Fit = sum(weight * utility)/sum(weight). Missing or invalid weighted evidence excludes the profile, with an exclusion count; no imputation or reweighting. Additional display statistics do not influence eligibility. Ties use minutes descending, player ID and competition; optional distinct player mode deduplicates after ranking. Raw scores retain full precision; UI rounds display only.

Interpret fit as a user-defined descriptive match, not ability, transfer suitability, probability or prediction. Correlated features can double count the same characteristic; prefer a small, nonredundant set. Use per-90 metrics and appropriate minutes. Direction is a user preference, not universally favorable. The existing similarity model, archetypes, report catalogue and database are unchanged. Custom similarity weights and reusable saved templates are separate follow-up features.

Tests: `python -m unittest discover -s tests -p "test_scoutiq_recruitment_weights.py" -v` (12). Existing criteria tests should still pass (12). Run full suite locally and manually exercise all modes and watchlist navigation. No live Streamlit testing performed in the build environment.
