# ScoutIQ — Pizza chart options

Apply while working on `feature/team-statistical-profiles` (after the team profiles compatibility fix). This is a presentation-only extension; it does not change any model, source data, benchmark, database schema or existing PDF report.

## Install

Extract this ZIP at the project root, retaining directories. Run:

```powershell
python install_pizza_charts.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer checks all four UI source files for exact expected anchors and parses each modified file before writing. Backups of modified sources are placed outside the repository in a temporary directory. Re-running an already complete installation is safe. If the installer refuses a changed source, do not force it; provide the message and changed file.

## UI coverage

- Player profile: recorded-role scouting performance and similarity-model features.
- Player profile: complete percentile report and customizable charts (existing Pizza option now uses the shared renderer).
- Player profile: similar-player recommendation preview, descriptive or model fallback.
- Similar players: reference versus recommendation, descriptive and model tabs.
- Player comparison: two-profile descriptive and model comparisons.
- Advanced player comparison: up to five profiles, including watchlist-launched groups.
- Team statistical profiles: playing style and two-club comparison. Existing comparison bars remain available.

Radar remains the default. Pizza displays independent radial bars, a common 0–100 scale, numeric tick labels, and consistent metric order. Comparison charts use only shared valid feature IDs, never row order; labels and percentiles are preserved. Missing/out-of-range/non-finite values are omitted, never converted to zero. A real zero remains a real zero. At least three valid shared axes are required. Existing raw statistics tables remain available. Colors are numeric percentile bands, not judgments of quality. Each pizza can be exported with the Plotly camera icon. Ordinary scatter, PCA, time-series, distribution and raw-value bar charts stay unchanged. PDF reports retain their existing layout/radar; the Pizza charts are interactive/PNG exports only in this update.

## Acceptance

1. Switch from Radar to Pizza and back on a player profile, including model section and complete percentile report.
2. Verify Similar Players preview and both comparison tabs. Select a pair with different seasons or the same name; exact identity/season remains in the existing profile metadata.
3. Compare 2–5 players and switch metric selection; all pizza charts must display the same shared axes in the same order. Check a known missing metric is omitted, not zero.
4. Open Team statistical profiles; test playing style and Compare clubs tabs. Change selected chart metrics and home/away scope. Values should agree with corresponding percentile tables.
5. Verify each chart PNG download and that existing radar, tables, PCA, comparison navigation, and PDF export remain usable.

The 11 synthetic renderer tests passed in the build environment. Installer anchor/idempotence checks were performed on a reconstructed app baseline, the actual supplied advanced and team UI modules, and the exact extended-profile hook from the remote source. Streamlit and real local data were unavailable; browser acceptance and the complete local regression suite are required. Source rights remain unresolved; keep generated player/team data and exports local.
