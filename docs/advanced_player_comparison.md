# Advanced player comparison — local feature package

Base: `develop` after overview quick actions (PR #21). Install on `feature/advanced-player-comparison`.

## Installation

1. Check that GitHub Desktop is on the new branch and the working tree is clean.
2. Extract the contents of this ZIP into the ScoutIQ repository root. The `src`, `tests`, and `docs` folders merge into the existing folders; no existing file is supplied as an overwrite.
3. In the same environment used to run ScoutIQ, from the repository root, run `python install_advanced_comparison.py` once. It checks all three source anchors and parses all patched files before writing them. If an anchor does not match or it is already installed, the script stops without writing the three existing files. Check `git diff` before committing.
4. Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`.
5. Run `python -m streamlit run streamlit_app_v4.py`.

## What changed

- Existing two-player mode remains the default and retains its original implementation, including pair reports.
- Advanced mode compares 2–5 distinct exact (competition, season, player ID, recorded position) profiles within one role. Same player in different recorded seasons/competitions is allowed.
- Each profile's own season and role defines its benchmark. Choose pooled covered leagues or its own competition; peers have 900+ positional minutes and at least 10 finite observations per metric. No cross-league strength correction.
- Custom selection covers the existing role-specific descriptive metric registry. No new model or metric definitions. Charts use only axes shared by every selected profile; table retains missing values as blanks. The raw chart uses a single metric to avoid mixing units.
- Up to three largest eligible absolute percentile gaps (minimum 15 percentage points) per comparison relative to reference. These are descriptive presentation thresholds, not a calibrated model. No 'best player' judgment from percentile alone.
- Validated equal-weight model RMS from reference for ML-ready pairs only; descriptive metric selection and percentile benchmark do not alter similarity distance.
- Watchlist group navigation selects up to four other available same-position saved profiles; existing pair navigation remains available. No write to shortlist or database from comparison itself unless user explicitly saves a profile through the existing watchlist flow.
- In-memory local CSV and PDF export; PDF includes identity, selected metrics, peer counts, reference gaps, RMS, notes, shared radar when 3–16 shared axes, optional original written assessment sections. Written assessment uses its original verified benchmark rather than recomputing text for a custom selection. PDF does not include all interactive bar charts or linked evidence appendix; existing pair and individual exports remain available for evidence detail.
- No database migrations, new dependencies, data regeneration, training, or changes to models. Source data rights remain unresolved. Do not commit generated player-level exports or data.

## Acceptance checks

- Existing two-player comparison opens normally; charts and pair PDF still work.
- Select three same-role players, then five; ensure each has a distinct chart trace and exact historical identity.
- Compare two seasons of the same player; labels must remain unique.
- Change reference, selected metrics, and benchmark; inspect peer counts, gaps, and consistent RMS.
- Choose a profile below 900 minutes or without ML eligibility; check warnings and missing RMS while descriptive comparison works.
- Choose fewer than three shared metrics and inspect the missing-data behavior.
- In Watchlists, inspect one profile and choose 1–4 other same-role entries, then open advanced comparison. Return to Watchlists and open normal pair comparison.
- Prepare/download PDF; change metrics/benchmark and verify the old PDF is not offered for new inputs. Download CSV; check exact profiles and selected columns. Test stored written assessment checkbox.
- Confirm original app navigation and overview quick actions still function.

Validation performed in package environment: 11 synthetic unit tests passed, including charts and in-memory PDF. Streamlit, PostgreSQL, complete original test suite, and real local artifacts were not available there, so local acceptance remains required.
