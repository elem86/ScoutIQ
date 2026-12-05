# ScoutIQ — Nine-role Streamlit v4 preview

**Status:** local preview, after Notebook 20. No network data, retraining, publication, database writes or replacement of v3.

## Install

1. Check out `feature/multi-position-profiles` after a successful Notebook 20 run.
2. Extract `ScoutIQ_streamlit_v4_preview.zip` into the repository root (`D:\Programming\ScoutIQ\ScoutIQ`). It adds four files but does not replace `streamlit_app.py` or existing backend modules.
3. Keep existing project files: `src/scoutiq_similarity.py`, `src/scoutiq_app_support.py`, `src/scoutiq_nine_role_similarity.py`, plus all local `data/processed` artifacts from Notebooks 16A/16B/18C/20.
4. From the existing project environment, run:

   ```powershell
   python -m unittest discover -s tests -p "test_scoutiq*.py" -v
   python -m streamlit run streamlit_app_v4.py
   ```

5. To return to the original working v3, stop Streamlit and run:

   ```powershell
   python -m streamlit run streamlit_app.py
   ```

## Features and correctness safeguards

- **Four-part reference identity:** `(comp, season, player_id, position_group_observed)` is used for every profile lookup and similarity query. Two role profiles for the same player/competition/season are not conflated.
- **Nine roles:** Winger merges ML/MR/AML/AMR/FWL/FWR, while Full-back and Wide defensive role remain independent. Original match-level role minutes are available in the player profile; a match record does not track exact tactical position switches within a match.
- **Selected role switch:** the full profile offers other ML-eligible roles for that player's exact season and competition, without mixing standardized feature spaces.
- **Player profile:** season- and role-specific midrank percentiles (across included competitions, with >=900 role minutes); radar and horizontal percentile plots; exact position-level source values where available; advanced standardized values; career history with separate profiles for each eligible role.
- **Raw features:** values use `multi_position_features/observed_position_features.parquet` for unaffected positions and `wide_position_consolidation_experiment/wing_experiment_merged_features.parquet` for Winger. Never substitute overall-season values for missing role-specific fields. If optional files cannot be loaded, retain percentiles and show a diagnostic.
- **Similar players:** equal-weight RMS standardized similarity, top-k filters, no repeated candidate player, feature-level distance explanations. Winger similarity uses the *11-feature wide_union* vector; its two archetypes use the separately selected 8-feature clustering model.
- **Comparison:** only two profiles of the *same* recorded position; distinct competition, season and player labels are displayed, including when a single player is compared across seasons.
- **Unclassified substitutes:** displayed in position-minute experience totals but excluded from positional modelling; no claims about exact in-match tactical roles.
- **Exploratory status:** similarity distance is not scouting talent or future performance. Temporal holdout was previously inspected; structured independent scouting evaluation remains deferred.
- **Safety:** source rights and player portraits remain unresolved. Do not deploy publicly or publish the protected player-level data or local artifacts.

## Local v4 acceptance checklist

1. **Start:** side navigation displays **Nine-role v4 preview**, overview shows **24,589 profiles / 9 positions**; no stale-fingerprint load error.
2. **Explorer:** position dropdown contains **Winger**, no **Wide midfielder**; role profiles with the same player/season can coexist.
3. **Individual player:** find a player with two recorded eligible roles; verify profile picker/role switch, different minutes, positional percentiles and radar; check source role totals including any unclassified minutes.
4. **Full profile:** inspect `Source feature value` and advanced standardized stats; values change with role and are not borrowed from overall season.
5. **Similarity:** choose a Winger reference, select a specific role, run filters; see 11 distance-contribution features and updated recommendations, including selected candidate profile.
6. **Comparison:** choose the same position for two players (or one player in two seasons); names and labels are correct and radars render on dark background.
7. **Regression:** `python -m unittest discover -s tests -p "test_scoutiq*.py" -v` passes. v3 still starts from `streamlit_app.py`.

## Tested with package creation

- Syntax compilation of v4 modules/app.
- Ten source-independent v4 UI helper unit tests.
- Earlier backend/v3 synthetic tests passed together in the package author's environment (47 tests total). Actual Streamlit browser execution and access to the user's local Parquet data were **not** available there; those require the local checklist above.

## Git policy

Keep `main` untouched; continue on `feature/multi-position-profiles` until v4 passes locally and is reviewed. Keep player-level source files, generated Parquet/CSV, model Joblib files, credentials, MHTML, faces/portraits and exported review samples out of public Git history until usage rights are clarified. Submit the code/docs/tests after testing and clear outputs from committed notebooks. Merge to `develop` only after local acceptance; do not overwrite v3 before approval.
