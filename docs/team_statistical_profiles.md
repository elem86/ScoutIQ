# ScoutIQ — Team statistical profiles

## Install

On `feature/team-statistical-profiles`, extract the ZIP in the repository root and run:

```powershell
python install_team_statistical_profiles.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer adds four guarded hooks to the existing app: import, sidebar option, cache reload, and routing. It makes a backup in a temporary directory outside Git and is idempotent. It expects the merged PCA page. If your local app differs, it fails before writing instead of guessing. No new dependencies, model fitting, database writes, notebook runs or data regeneration. Existing player and visual pages remain unchanged.

## Source and methodology

- `data/processed/openplay_v0_1_0/matches_clean.parquet`: authoritative recorded fixture identity, scores, date and home/away clubs; optional recorded formations.
- `data/processed/openplay_v0_1_0/player_match_clean.parquet`: identified players and additive event counts, starter flag, team identity and recorded position. Only the selected competition-season's matches are loaded with Parquet filtering. Three scopes are cached in memory by source size/mtime. Existing global ML fingerprint checks remain intact; this feature does not cryptographically verify all team events.
- Two team perspectives per fixture. Scores and W/D/L/points use the recorded fixture score, not sum of player goals (own goals etc.). Excluded/missing fixtures mean these are not official league standings.
- Event totals sum all recorded played rows, including zero-minute rows because these may have events. Each team side requires exactly 11 identified starters, known starter status for all its recorded players and positive aggregate minutes. This conservative screen cannot prove substitute/event completeness. Every metric's contributing counts must be finite and nonnegative; a missing count in any recorded row invalidates that team-side metric. Opponent evidence is joined on fixture and opponent team ID. Paired metrics require both sides' evidence. A bad ratio numerator is invalidated at player-row level. Missing evidence is never filled with zero.
- Rates use mean across valid recorded team fixtures, not per player-minute. Percentages use summed numerator / summed denominator across valid fixtures, not averages of percentages. Zero denominator means unavailable. Pass share is the selected club's passes divided by both clubs' recorded passes in paired fixtures, **not possession**. Long balls / 100 passes is a recorded event ratio, not a style classification. No PPDA, pressing, possession-adjusted metrics, off-ball metrics, transfer valuation or cross-league adjustment is inferred.
- League percentiles: numeric midrank, same competition, season and venue selection, minimum five valid fixtures and at least 80% coverage per team per metric; at least five qualifying clubs. The target must also qualify. High numeric values are not necessarily positive. The 75th/25th percentile style summary is descriptive, not a quality ranking. A team with partial coverage may have a raw average while its percentile is suppressed.
- Squad minutes are club-specific, per recorded role, from positive-minute appearances in selected fixtures; Wide midfielder consolidated into Winger, unclassified retained. Exact direct player links require an ML-index profile. The opened player profile is competition-season-position scoped, not club-specific; transfers can span clubs. Other players can be located through Player Explorer.
- Source rights remain unresolved: no public deployment or sharing of generated club/player data. Do not commit Parquet, credentials, CSV exports or screenshots containing restricted data.

## Local acceptance

1. Select an available competition-season and familiar club. Verify recorded fixture count, score, xG, goals against and W/D/L against match logs. Check one team's pass accuracy using total completed / attempted passes. Confirm event coverage counts are plausible; investigate low coverage before approving.
2. Switch Home/Away and ensure fixture counts partition all matches. Compare two clubs from the same league/season, switch metrics and check the percentile gaps. Change radar metrics; insufficient coverage should suppress axes, not create zeros.
3. Review match history and recent form 5/10/20, especially missing xG and incomplete season. Confirm recorded formations reflect source values; unknown is retained.
4. Squad role minutes: inspect a player who transferred, verify club-specific minutes, then open the exact player-season-role profile; test watchlist save. Check that zero-minute rows do not add squad exposure.
5. League overview and CSV download: check team-level rates, metric coverage fields and results. No official standings claim.
6. Test existing PCA, advanced comparison, watchlists and profile routes. Use Reload and verify local artifacts to clear team cache too.

## Validation

Synthetic backend tests cover duplicate keys, identity, score vs event aggregation, opponent mapping, per-match and weighted rates, missing events, incomplete starter rows, coverage-aware percentile, home/away, zero-minute events, transfer minutes, formations and guarded integration. The Parquet loader roundtrip is opt-in based on PyArrow availability. The development environment does not contain actual Parquet data, PyArrow or Streamlit; full local regression and browser acceptance remain necessary. Installer hooks were checked against the current remote feature branch source.
