# ScoutIQ natural scouting language fix

Stop Streamlit. Extract into the development project root (not the clean test release).
Run `python install_natural_scouting_language.py --dry-run` then `python install_natural_scouting_language.py`.
The installer supports the verified pre-expansion source or the preceding football-language patch. It backs up changed files, preserves line endings and refuses unexpected edits. No databases or signed analytical source files are modified.

Run `python -m unittest discover -s tests -p "test_scoutiq_recruitment*.py" -v`.
Restart Streamlit and interpret: Defender good with the feet who is also physical good with headers
Expected: suggested Centre-back (editable), passing accuracy and aerial-duel success, highest 20% each. Physical qualities are unmeasured and must be reviewed separately. Heading is approximated by aerial duel success, not a header-only measure. Season is still chosen by the user.

The expanded phrase families do not require a language model. They do not claim general language understanding. Rebuild the clean release only after local acceptance.
