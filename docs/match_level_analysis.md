# ScoutIQ historical analysis v2.2 — match logs and rolling performance

## Install and run

Requires the existing v2 match analysis installation and v2.1 reconciliation fix. Extract this v2.2 patch at the repository root on `feature/historical-player-analysis`, overwriting the match analysis source, UI, tests and this document. No installer is required. For a fresh v2 installation, run the original installer first. Run:

```powershell
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The original v2 installer adds only an import and a call after the existing historical panel. It refuses missing/partial/unrecognized hooks, preserves line endings, backs up the original app outside the repository, and is idempotent. No signed statistical sources, existing report catalogue, model artifacts, database schemas or data files are changed. Existing local Parquet support (PyArrow) is used. No network or database connection is required by this feature itself.

## Source contract

- `data/processed/openplay_v0_1_0/player_match_clean.parquet`: match_id, player_id, team_id, is_starter, position, minutes_played, position_group_observed, additive event columns (Notebook 16A/16B).
- `data/processed/openplay_v0_1_0/matches_clean.parquet`: match_id, comp, season, date, home_team_id, away_team_id, home_team, away_team (Notebook 16B).
- `data/processed/scoutiq_ml/multi_position_foundation/observed_position_foundation.parquet`: existing position-minute usage loader.

The loader reads only the selected player's appearance rows via a Parquet filter and the match dimension. It uses the match dimension for competition/season/date and determines club, opponent and home/away from team IDs. Unknown starter labels remain unknown. No inferred scores, ratings, lineup intervals, missing fixtures or transfer history. It rejects duplicate keys, unmatched matches, conflicting metadata, invalid dates/minutes and team identity conflicts. It reconciles all positive-minute appearance totals by exact competition-season-consolidated role against the existing usage artifact before displaying data. Missing/invalid event counts are not replaced with zero. This reconciliation verifies minutes, not every source event or a cryptographic fingerprint. Existing application fingerprint checks remain unchanged.

Zero-minute records are excluded, consistent with the position-specific foundation. Wide midfielder and Winger are consolidated; unknown recorded roles are retained as Unclassified substitute. The match-recorded position is not an exact in-match position interval. The app caches at most 24 player match frames in memory, keyed by file size and modification timestamp; no persistent cache or exports are created by the backend.

## User interface

Open a Player Profile, below Career history & seasonal development, enable **Show match-level performance analysis**. Default scope is the selected competition-season and recorded role. Select all roles, any recorded competition-season, any season across covered competitions, or all recorded career. The latter can include appearances after the selected historical profile. Up to six metrics can be selected. Goalkeeping-only metrics are offered only in a goalkeeper-only scope. All tabs share filters and metric selection.

- **Match logs:** most recent first; date, club, opponent, home/away, source position, consolidated role, starter status, minutes, match ID, selected metric values and optional underlying event counts. Individual-match multi-metric chart uses chronological appearance order, with dates and opponents in hover labels.
- **Recent form & rolling performance:** 5, 10 or 20 trailing qualifying appearances; actual sample size/minutes and date range; recent summary; multi-metric rolling chart and matching table. Chart range is independent of the calculation window: default is the last N qualifying appearance endpoints, with explicit last 5/10/20 or all-history options. All calculations use the complete filtered history before slicing. Optional partial warm-up windows are enabled by default, marked by open circles, actual sample counts in hover and a Partial status in the table. Disable partial windows to show only full-window endpoints. Missing evidence remains a gap.
- **Consistency:** configurable minimum minutes per appearance (default 30), valid and eligible sample counts, median, quartiles, interquartile range, sample standard deviation. Spread requires at least three finite observations. No composite consistency rating.

Different metric units are plotted in separate panels; optional separate scales for each metric. Colors remain consistent across individual and rolling charts. Plotly legend toggles and PNG camera export use the existing chart helper.

## Analytical definitions

For a full trailing window of N qualifying appearances, including the current appearance:

- per-90 = 90 * sum(events) / sum(positive minutes).
- percentage = 100 * sum(successes) / sum(attempts), using existing 20-pass / 10-other-attempt benchmark thresholds. Individual match percentages require at least one attempt. Invalid ratio evidence (negative counts, successes greater than attempts) invalidates that metric's window.
- difference per-90 = 90 * (sum(A) - sum(B)) / sum(minutes).
- total = sum(events), not a per-90 rate or mean.

Partial windows use the available preceding appearances including the current one, with the same formulas and evidence rules. No earlier out-of-scope matches are borrowed. Partial totals are not directly comparable to full totals, and short samples may be less stable. For example, 25 qualifying appearances with a 20-match window yield six full windows; displaying the latest 20 endpoints with warm-up enabled yields 14 partial and six full windows. The latest summary remains identical to the last displayed endpoint when that endpoint is available.

All sums use floating point to avoid narrow integer overflow. A missing required count anywhere in the window makes that metric unavailable, without invalidating other metrics. Rolling windows are trailing only, never centered or forward-looking. Position filters skip intervening appearances in other positions; career scope may cross competitions, clubs and seasons. Same-timestamp ties use match ID for deterministic ordering. Charts use appearance number (not equally spaced calendar time), with date labels. Recent form means latest recorded qualifying appearances, not necessarily current real-world form. Consistency describes unweighted match-level distributions; it is not a talent or league-adjusted assessment. Small minute samples, role, opponents, tactics and competition affect interpretation.

## Acceptance

1. Panel opens on a player with many matches; all-role competition-season minutes match career timeline; selected-role minutes match positional usage.
2. Match logs show correct clubs/opponents, dates, starter status, role and minutes. Zero-minute rows absent.
3. Scope changes (role, all roles, season, career) update all tabs. Unclassified and merged Winger are handled.
4. Multiple metrics plot together with matching colors; mixed units separate, legends and PNG export work.
5. 5/10/20 windows update; recent summary agrees with final full rolling row. Check one metric manually against event sums and minutes.
6. Short histories show partial recent samples and clearly marked partial chart endpoints when enabled; full-only mode excludes warm-up endpoints. Changing display range does not change calculated values. Missing evidence remains missing.
7. Consistency minute filter and valid sample counts update. No spread estimates for fewer than three valid appearances.
8. Existing v1.1 history, visual analysis, custom weighting, reports and watchlists remain unchanged; run regression suite.

The build environment lacks the actual match Parquet files, PyArrow and Streamlit. The pure backend and installer were exercised using synthetic source frames; the real Parquet loader test runs automatically in the local environment if PyArrow is installed. Local source reconciliation and browser acceptance are required before merging. Source rights remain unresolved: do not commit local data, player-level outputs, screenshots containing private data, credentials or backups; do not deploy publicly.
