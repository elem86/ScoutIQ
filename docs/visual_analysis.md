# Visual analysis — additive integration

This patch adds an interactive visual explorer and a complete percentile/custom-chart panel in Player Profile. It does not change statistical feature definitions, signed report source files, trained models, similarity weights, recruitment ranking, databases, or PDF rendering.

## Install

Extract at the repository root. Run `python scripts/install_visual_analysis.py` to add the new import, navigation entry, catalogue route and profile panel to the currently installed app. The installer checks the existing application structure, preserves its other code and writes a backup outside the repository. If an installation is already recognized, it leaves the application unchanged. If the structure is unfamiliar or partly integrated, it stops rather than replacing the app. Do not extract the older full-app visual-analysis ZIP over the current app.

Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. Launch the app as before. No new dependencies if the current app runs.

## Visual analysis

Select recorded position and season, two different metrics, raw or percentile axes, optional bubble size, and league/archetype colors. Filter candidate leagues, minutes, age and ended careers. Candidate median lines are calculated from plotted profiles, not benchmark peers. Highlight players or select an exact profile to open or save to a watchlist. One point represents one competition-season-player-position, not one unique player. Missing axes and invalid bubble sizes are omitted. PNG export uses Plotly's browser camera icon, not a server-side image renderer.

## Player Profile

Open Complete percentile report & custom charts. All available metrics are grouped by category. Default reference: same recorded role and season, all covered leagues, at least 900 positional minutes and 10 finite peers for each statistic. Alternative league and age-group references are descriptive only and do not affect default model rankings. Estimated age intervals must be entirely within the selected age filter. Select 3–12 finite-percentile metrics for a radar or pizza chart. Numeric percentiles are not ability grades. Counts and efficiency are distinct; missing values are not zeros.

## Acceptance

1. Scatter: change axes, position and season; verify hover values, candidate filters, colors, bubbles and medians.
2. Highlight and inspect a player; open and save the exact profile; download PNG.
3. Extended profile: switch benchmark from all covered leagues to a selected league or age group and inspect peer counts and missing values.
4. Select custom radar/pizza metrics; test an under-900-minute profile; download PNG.
5. Confirm existing weighted recruitment, custom/default similarity, written reports, PDF exports and watchlists still work.
6. Run all regression tests.

Validation: 16 visual/integration tests pass on a reconstructed local codebase; live Streamlit is not installed here and actual local data are not available. The installer was tested on the reconstructed latest application and representative Windows CRLF source. It cannot certify the user's uninspected local branch. Existing chart configurations are not saved; chart clicks do not open profiles directly (use the inspection selector). Do not publish player-level charts while source rights remain unresolved.
