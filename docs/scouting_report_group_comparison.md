# ScoutIQ v4.4.3 — Named radar axes and group shortlist comparisons

Apply on feature/scouting-reports after v4.4.2. Overwrite the supplied files only. No data regeneration, database changes, model changes or new dependencies.

- All PDF radars use metric names instead of numeric labels; corresponding tables use metric names directly.
- The shared main Streamlit table helper uses a one-decimal numeric display format for percentile columns without modifying data used by other computations. Raw values retain their existing precision.
- Detailed shortlist PDFs put group comparisons before individual reports. Group by recorded role. Use each profile's own season benchmark, and align finite 0–100 percentile axes by metric ID. At least three shared axes are required. Missing data is not zero. For larger role groups, split into balanced batches of at most five profiles, retaining every saved available profile. Singletons retain their individual report. Raw values, percentile and valid peer counts are shown for all group metrics, including unplotted metrics. RMS is optional against the first available profile in each batch, and does not describe player quality. Individual PDFs and compact watchlist exports are preserved.

Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. Reconstructed v4.4.2 baseline: 183 tests, one skipped. v4.4.3 adds eight tests and updates two existing tests for the intentional new layout/group behavior. Local Streamlit and PostgreSQL acceptance remains necessary. No player-level outputs should be committed. Source rights remain unresolved.
