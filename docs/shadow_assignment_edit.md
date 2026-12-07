# Edit Shadow Squad player assignments

Requires the original Shadow Squads feature. Compatible with the Quick Add patch.
Extract into the repository root, overwriting the two Shadow Squad source files.
No installer, database migration, or reinitialization is needed.

In Shadow squads, select a scenario and the source formation slot. Expand **Edit existing player assignment**, choose the assigned player, and choose another tier or same-role slot. Empty destinations support a move; occupied destinations support an explicit two-way swap, after checking the confirmation box. The preview lists both directions. Save uses the existing scenario revision check; a concurrent edit is rejected, not overwritten. Exact profile snapshots, even unavailable historical profiles, are preserved. Positional requirements and priorities stay at their original slots. Different recorded roles cannot be used as destinations; select an appropriate exact profile from the catalogue instead. The existing Assign a player section supports replacement, now with explicit confirmation specific to the selected player and assignment. Removal remains available in the assignment list.

## Tests

`python -m unittest discover -s tests -p "test_scoutiq*.py" -v`

10 new backend tests plus 39 prior Shadow Squad and Quick Add tests passed in the build environment. Python compilation passed. Full local suite and live Streamlit/PostgreSQL testing remain required. Test promotion into an empty first choice, swapping into an occupied first choice, moving between LCB/RCB, rejecting a different recorded role, confirming replacement, and persistence after restart. Existing quick-add buttons must still work. No data or database credentials are included.
