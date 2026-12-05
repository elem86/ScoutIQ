# ScoutIQ Streamlit v4 — navigation and role-switch fix

This patch replaces `streamlit_app_v4.py` and adds a small pure session-state
helper with regression tests. **It does not replace v3**, any model, Parquet,
Notebook 20, or the similarity backend.

## Fixes

1. `View selected position` no longer causes `StreamlitWidgetAlreadyInstantiatedError`:
   it has been removed. The position selectbox uses `on_change`, so changing a
   role immediately updates the selected four-part profile, radar, percentiles,
   minutes and table values on Streamlit's automatic rerun.
2. Navigation no longer writes directly to the sidebar radio's widget-owned
   `nav` key after it has already been instantiated. Opening profiles queues
   the requested page, and `main()` applies it *before* constructing the radio.
3. A role dropdown value is synchronized with externally opened profiles
   before instantiating the widget; otherwise its cached selection might
   disagree with the actual displayed profile.

## Installation

Use this patch **on `feature/streamlit-v4`** (after the nine-role backend has
been merged to `develop`). If you have not split branches yet, do that before
committing this UI fix. Back up your modified v4 app if you made local changes.

Extract the ZIP into the existing repository root, replacing only
`streamlit_app_v4.py`; the other files are new under `src`, `tests`, `docs`.

```powershell
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

## Acceptance checks

1. Navigate to **Player profile** and select a player with two ML-eligible
   roles in one competition/season. Use the `Switch recorded position` dropdown.
   The **role label, profile minutes, radar, percentile bars, values and
   archetype** must immediately reflect the selected role; no second button.
2. Return to the previous role; values revert.
3. Use **Player explorer > Open full profile** and **Similar players > Open full
   profile**. Both must open Player profile without `nav` exceptions.
4. From Player profile, open another historical profile; its dropdown and
   radar must match. Also test same player/season with a different position.
5. The **Recorded positions in this season** chart deliberately shows all
   positions in that season; its aggregate totals are expected to stay the same
   when switching between role profiles for that season.
6. v3 still starts from `streamlit_app.py`.

### Validation scope

The new six pure-state/static regression tests and the existing synthetic
suite passed in the authoring environment. Full Streamlit browser behavior and
source-data accuracy require testing on the user's local machine.
