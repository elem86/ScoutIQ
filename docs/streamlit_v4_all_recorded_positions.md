# ScoutIQ Streamlit v4 — all recorded roles in player profiles

## Why
The nine-role release-candidate index includes only complete-case ML profiles with at least 450 recorded positional minutes. Using that index alone for the player's *position selector* hid legitimate match positions, notably a 627-minute Attacking Midfielder role and a 180-minute Winger role. Model eligibility is distinct from recorded positional experience.

## Change
- The **Player profile → Switch recorded position** menu uses the complete position-level statistical source (`multi_position_features/observed_position_features.parquet`) and the consolidated Winger source (`wide_position_consolidation_experiment/wing_experiment_merged_features.parquet`). It retains every mapped, positive-minute role and combines former Wide Midfielder/Winger roles into one Winger entry. Unknown substitute minutes remain visible in the season breakdown, not as a positional model.
- **ML-ready** roles retain all previous behavior, archetypes, similarity-model radar and rankings.
- **Recorded but not ML-ready** roles display position-specific minutes, club metadata, goals, assists, xG, xA and available descriptive scouting metrics. They **do not receive** fabricated model z-scores, cluster archetypes, or similarity results.
- Recorded roles under 450 minutes have an explicit small-sample warning; recorded roles at least 450 minutes but absent from the index show an incomplete-case/ML-unavailable warning. The 900-minute benchmark cohort is unchanged.
- Position switching continues to update via the existing safe `on_change` callback, preserving navigation semantics.
- For a profile absent from the ML index, career history still displays ML-ready historical profiles, and the dropdown allows opening one without assuming the current role exists in that historical list.

## Install
Extract the package at the repository root on `feature/streamlit-v4`, replacing the existing v4 files. No notebooks, Parquet data, joblib models, or v3 app files are changed.

```powershell
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

## Manual acceptance
1. Open a player with existing CM and Wide defensive role ML profiles.
2. Confirm an additional 627-minute AM role appears if recorded in the source; switch to it and inspect role-specific attacking output and descriptive feature tables. The ML-model radar must be absent for this role if it is not in the model index.
3. Confirm the same player's 180-minute Winger role appears and has an explicit below-450-minute warning. It must not be presented as ML-ready.
4. Switch back to CM and Wide defensive role; verify model radar/cluster, charts and navigation continue to work.
5. Open another player and season; verify no stale selector options.

## Limitations
One recorded position is attributed to an entire match appearance. Recorded role minutes are not proven to be the player's exact tactical minutes within each match. Descriptive percentiles against 900-minute ML-ready peers can be unstable for 180-minute samples. This is a local UI change; no independent football scouting validation or source licensing resolution is implied.
