# ScoutIQ v4.1 — scouting-first interface

Branch: `feature/streamlit-v4`. This is a UI/read-only feature change. Existing similarity index, model files, and preprocessing remain unchanged.

## Data and behavior

- Explorer, Player Profile (including historical selectors), and Player Comparison use a union of all positive-minute mapped recorded-role rows from Notebook 16B and the consolidated Winger table from 18C, plus the approved ML index. The four-part key remains competition, season, player ID, recorded role. Unclassified substitutes remain in the season minutes breakdown, not a separate scouting position.
- The 18C merged Winger table contains additive totals and model features but not every presentation rate or metadata field. Read missing season metadata and the latest observed wide-role club from the original 16B wide roles. Recalculate missing Winger per-90 presentation metrics from merged totals, not from a different role or an average of the old rates.
- The Explorer and Comparison minimum recorded-minute filters default to 1. The two selected profiles must share a position; different seasons and non-ML profiles are valid. Search names to narrow dropdowns to the 250 displayed matches. Raw statistics remain available even when a benchmark is unavailable. G+A is shown only when both totals are available.
- Scouting descriptive percentiles use raw per-metric midranks across all recorded profiles in the same position and season with >=900 positional minutes (all covered competitions), including profiles missing unrelated ML features. At least 10 finite peers per metric are required; this is a provisional display guardrail, not a statistical confidence threshold. The selected player's own minutes need not meet the benchmark threshold. Percentile values can change versus v4 because the descriptive cohort now includes non-ML profiles. Model percentiles and distances retain their original definition. A cross-season comparison uses each profile's own season benchmark. Missing values remain missing. The radar only uses jointly available percentile axes (minimum 3 for a comparison); the descriptive table keeps all configured metrics.
- Sample categories: 1–179 very limited; 180–449 limited; 450–899 emerging; 900–1799 standard; 1800+ established. These labels are descriptive, not calibrated reliability probabilities.
- Similar Players and model comparisons still use the release candidate index. A model distance, standardized feature radar or archetype is not invented for a non-ML profile. No experimental retrieval for below-450-minute players is introduced.
- If raw sources cannot be loaded, the UI explicitly reports limited catalogue coverage and falls back to indexed profiles. No underlying data is written. Keep data local because source rights remain unresolved.

## Local acceptance checklist

1. Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`.
2. Launch `python -m streamlit run streamlit_app_v4.py` (add your preferred server arguments if needed).
3. Explorer: search McKennie with minimum minutes 1, filter AM and Winger, and open the 627- and 180-minute roles. Increase the threshold and verify lower-minute rows disappear from results only, not the full-profile recorded-position switch.
4. Profile: change among CM, Wide Defensive Role, AM and Winger. Check exact role totals (goals, assists, G+A, xG, xA), radar features, minutes and historical selection. A non-ML role should show no archetype. The season usage breakdown should stay unchanged.
5. Comparison: choose AM, minimum minutes 1, McKennie's 627-minute profile, and another AM with 400 or 800 minutes. Verify both appear, their raw rates remain available and sample warnings are visible. Try a player without any ML-ready season profile, and a same-player cross-season comparison. Raise the minimum-minute filter to verify it works. Verify model distance is displayed only for two ML-ready profiles.
6. Similar Players: repeat a prior reference search with the same filters. The ranking and distance should match the release candidate; no new sub-450-minute candidates enter the validated engine.
7. Check the original v3 app is unchanged.

Testing here: 73 unit tests passed on the available previous test suite plus six new synthetic regressions, and the two changed Python files compiled. Full Streamlit browser testing and real Parquet loading were not possible in this environment (Streamlit and a Parquet engine are not installed). The local source files are not included in this package.
