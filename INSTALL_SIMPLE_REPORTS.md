# Single scouting assessment policy

This supersedes the optional AI integration ZIP. Stop Streamlit before applying. Extract into the project root on `feature/final-report-integration`.

```powershell
python install_simple_scouting_reports.py --dry-run
python install_simple_scouting_reports.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The installer accepts the original merged UI or the exact previous AI integration patch. If the earlier ZIP was only extracted, it archives its unused files. If it was installed, it reverses only the known report UI/PDF edits. It refuses unfamiliar edits. Original files are backed up under ignored local data before changes; all checkpoints, review databases, models and signed sources remain untouched. `README_replacement.md` is a reference for manual merging if you customized README; it is not intended as a second public README. Remove the extracted reference and this installation note before committing if desired.

The existing deterministic v2.1 loader remains the sole written assessment source, with existing integrity checks and PDF workflow. AI drafts are retained as private research, not displayed or exported. No additional generation, review controls or runtime Ollama requirement. README and DATA_LICENSE record the source attribution and the unresolved redistribution rights. The single full public release remains a future packaging task, conditional on verification of rights.

Manual acceptance: open a profile with a stored written assessment, check only one written report is shown, export selected-position and all-position reports, and confirm they contain the matching statistical text. Repeat with Ollama stopped. Missing catalogue behavior remains unchanged. Verify GitHub Desktop does not show report databases or player data.
