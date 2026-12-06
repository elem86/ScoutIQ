# ScoutIQ v4.4 — local PDF scouting reports

## Install

Use the existing virtual environment on `feature/scouting-reports`. Install the extra dependency with `python -m pip install reportlab`. No migration or notebook run is required. This module only reads existing calculated scouting inputs and watchlist snapshots. ReportLab imports are deferred until a report is requested, so the existing application can still be opened without it. The report tests require ReportLab.

## Use

- Player profile: choose an exact competition/season/player/position; expand **Export player scouting report (PDF)**. Add optional observations and choose 0, 5 or 10 similar players. Click **Prepare PDF**, then **Download PDF**. The optional search uses the existing nine-role engine, same season and role, all covered competitions, 900+ candidate minutes, and excludes known ended careers. No search is run for descriptive-only references. Reports contain goals, assists, G+A, xG, xA, descriptive percentile radar and table, and the season position breakdown when available.
- Player comparison: choose two distinct profiles in the same role, including historical or limited-minute profiles. Expand **Export player comparison (PDF)**, enter notes, prepare and download. Only shared finite percentile axes are plotted; the table retains available values. Each player uses their own season benchmark. Model RMS distance is included only when both profiles qualify.
- Watchlists: select an active watchlist, then expand **Export active watchlist (PDF)**. The export uses saved profile identity, club and minutes at time of saving, and current persisted notes/priority/status. Save any pending edits before exporting. This is a shortlist snapshot, not a new statistical ranking.

PDFs are produced in memory, not written to the repository. The prepared-download state is scoped to each panel and changes in selections, report notes, metric tables or saved entries invalidate it. Prepare again if source artifacts have been refreshed. Individual report notes are report-only, not persisted automatically in the watchlist. The PDF uses available installed fonts (Arial, DejaVu Sans or ReportLab Vera); no fonts are distributed with this update.

## Validation and limitations

The reports reuse existing descriptive statistics, preserve the 900-minute/10-valid-peer benchmark, and never assign missing data a zero. They do not train a model, write to PostgreSQL, or generate subjective scouting assessments. The optional similar-player section uses the original validated retrieval API. All reports include source-rights and analytical limitations. Do not distribute real player-level reports until rights are resolved. Independent scouting validation remains deferred. Live browser testing and database-backed shortlist export must be checked locally. Test with `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. The opt-in database test retains its existing behavior.
