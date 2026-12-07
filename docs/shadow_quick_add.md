# Shadow squad quick-add integration

## Install

Requires the original Shadow Squads package installed on `feature/shadow-squads`. Extract the quick-add ZIP into the repository root and run:

```powershell
python install_shadow_quick_add.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer checks all four existing files before writing any changes, preserves line endings, and is idempotent. It adds the individual quick-add editor to the shared `save_profile_button` and a direct hook for Watchlists. The original watchlist button is preserved. It adds batch hooks to single-role and multi-role Recruitment search and both Similar players recommendation sections. The Shadow squads page itself keeps its existing assignment editor. No additional database migration, new dependency, source-data regeneration or retraining is required.

## Use

Initialize the original shadow squad table and create a scenario first. Select a player on Player profile, Player explorer, Recruitment search, Similar players, Player comparison, Visual analysis, PCA player maps, Team statistical profiles or Watchlists. Choose **Add to shadow squad**. Select a scenario, compatible formation position, empty assignment tier and the position's priority. Click **Save to shadow squad**. The editor closes and shows a confirmation on the same source page; no navigation to the squad is required.

For a batch, select **Add multiple results to shadow squad** on Recruitment search or Similar players. Select the scenario, compatible slot and one to three distinct player profiles. The number of available targets is limited by empty target tiers; candidates must match the slot's recorded role. Multi-role search results are filtered by the selected slot. Preview the proposed assignments, then save. The selection order fills empty Target 1, Target 2 and Target 3 tiers in that order, skipping occupied tiers. All chosen targets are written in one optimistic-locking update. For another position, open the panel again and choose another slot.

## Safeguards

- Both individual and batch additions use the same exact historical competition-season-player-role identity as the existing scenario editor.
- Never replace an existing assignment through quick-add. Use the main squad editor for deliberate replacements.
- A player can appear only once in a scenario, even if a different season or role is selected. A player can be saved in multiple different scenarios.
- Priority is slot-level and defaults to the existing priority. Position notes are preserved.
- No current transfer availability, preferred foot or side suitability is inferred.
- Database errors are isolated to an opened quick-add panel. No database lookup occurs when a panel is closed.
- Scenario revision is checked at write time; stale concurrent changes are not silently overwritten or retried.

## Local acceptance

1. Initialize Shadow squads and create two scenarios. From a Recruitment search result, add a target and verify the user stays on the results page.
2. Add two or three more players to a different empty position using batch selection. Verify the preview matches the saved assignments and existing assignments are not overwritten.
3. Try another historical profile of an already assigned player: it should be rejected. Check a formation without the requested role: no compatible slot should be offered.
4. Test the individual button on Player profile, Player explorer, Similar players, both comparison modes, Visual analysis, PCA maps, Team statistical profiles and Watchlists. Team direct additions retain the existing eligible-profile restrictions. Confirm that Add to watchlist works unchanged.
5. Restart Streamlit and verify saved assignments. Test two scenarios independently, and check slot priorities and notes.
6. Run the full regression suite.

## Validation in the build environment

18 new tests and 21 original shadow-squad tests passed (39 total). Python compilation passed. Each installer anchor occurred exactly once in the current remote `feature/shadow-squads` source files; the original installer is still required locally. Synthetic tests cover exact identity, missing minutes, empty tiers, duplicate identities, capacity, batch allocation, single-write persistence and stale-write behavior. Streamlit and psycopg are unavailable in the build environment, so actual browser and PostgreSQL integration testing remains necessary. No GitHub or Trello writes were made as part of this patch.
