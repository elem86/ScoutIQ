# Streamlit v4 — recorded-role scouting metrics (UI only)

Use on `feature/streamlit-v4`. The existing v3 app, models, nine-role
retrieval and fit artifacts remain unchanged.

## Presentation

- Selecting another recorded role updates the profile before rendering.
- Player cards show **Goals / Assists / xG / xA** from the **selected
  recorded-role source**, never full-season totals or an unrelated role.
  Missing values appear as an em dash; zero is a real recorded zero.
- The default scouting radar has a curated metric set for each of nine roles.
  CM includes xG, xA, goals and assists per 90; Wide defensive role
  prioritizes tackles, interceptions, recoveries, progressions and crossing,
  but still includes xG. Changing CM ↔ Wide defensive role therefore changes
  both the values and the dimensions displayed.
- Scouting percentiles are midranks among ML-ready >=900-minute profiles
  within the SAME recorded role and SAME season. Each statistic uses
  only peers with a finite exact recorded-role value; no imputation.
- The existing **similarity-model radar** remains in an expander and uses
  precisely the original model feature registry. Scouting metrics DO NOT
  enter model RMS distances, clustering, or recommendation ranking.
- Head-to-head scouting comparisons use shared available role metrics and
  separate season cohorts where seasons differ.
- In-match position switches are not observed; all actions are attributed
  to the one role recorded for each match appearance.

## Acceptance checks

1. McKennie, latest season: choose Central midfielder. Expect xG/90,
   xA/90, goals/90, assists/90 and central midfield progression/defense.
2. Switch to Wide defensive role. Expect defensive/wing-back feature
   dimensions and different role-attributed totals; the original season
   minute distribution stays constant.
3. Goals / Assists / xG / xA cards change with the chosen role, and
   only reflect that role's appearances. Missing data shows '—'.
4. Expand model radar: compare its different, smaller feature list.
5. Test player comparison, search, and navigation in v4; v3 stays intact.

Run: `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`
Then: `python -m streamlit run streamlit_app_v4.py`.
