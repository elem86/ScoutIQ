# Profile-level similar players (v4.3.1)

In Player profile, open **Similar players · [recorded position]** below the scouting statistics. The panel uses the exact four-part reference (competition, season, player ID, observed position). The initial search is same season, same position, all covered leagues, 900+ candidate positional minutes, ten results, excluding known ended careers. The user can choose 450, 900 or 1,800 minutes and 5, 10 or 20 results. These are display defaults, not changes to the similarity engine.

The recommendations are the existing equal-weight RMS backend results; lower distance means closer statistical characteristics, not quality or recruitment suitability. No duplicates or self matches are added; filters are never silently relaxed. The selected recommendation displays an aligned scouting percentile radar (model percentiles are an explicitly labeled fallback if scouting axes are insufficient), with exact-profile navigation, comparison and save-to-watchlist actions. **Open full Similar Players search** carries the reference and preview filters into the existing dedicated page, where all filters are available. Reference and recommendation retain their recorded role and season.

The original single-player model radar is available under **Advanced · Similarity-model feature radar**. A descriptive-only role still has its scouting statistics but cannot generate ML recommendations. No models, Parquet artifacts, SQL schema, or existing watchlist entries are changed.

## Local verification

Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. The reconstructed suite has 113 tests (112 passed, one opt-in PostgreSQL test skipped). The new tests use synthetic data and source wiring checks; the live Streamlit browser and actual local Parquet datasets were not exercised here.

1. Open an ML-ready player's profile; the panel lists up to ten same-season/same-position candidates by ascending distance.
2. Choose 20 results or change minimum minutes; the table and candidate selection update, with no stale candidate.
3. Select a recommendation; verify both radar traces change appropriately and exact profile links work.
4. Switch the reference's observed position or historical season; verify the list follows the new reference. Non-ML-ready positions show an explicit unavailable message.
5. Open full Similar Players search; the same reference and initial filters should reproduce the preview. Additional filters remain configurable.
6. Open side-by-side comparison and save a candidate to an existing watchlist. Verify previous recruitment search and watchlist functionality are unchanged.
