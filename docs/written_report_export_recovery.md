# Written assessment export recovery (v4.5.2)

The full-season export used to suppress per-position catalogue lookup failures. When written assessments are requested, individual and full-season player exports now require an exact matching stored assessment for every included role. If lookup fails, the error identifies the role and actual reason; a statistics-only export remains available by explicitly disabling written assessments.

The original `report-prep-1` signature hashes four data artifacts and four Python files. Git checkout on Windows can change LF to CRLF, causing a byte-level mismatch despite unchanged source content. The new reader checks the original digest against exact source bytes and LF/CRLF variants of the four Python files only. It does not normalize data artifacts, change the stored signature, modify the catalogue, or accept unrelated code changes. An exact stored digest match remains mandatory. The original batch signature algorithm is unchanged.

Install into the existing ScoutIQ v4.5.1 checkout. Restart Streamlit. Select a player and check the written assessment on the profile page. Export all positions with written assessments enabled. If lookup fails, copy the displayed error; do not regenerate or edit the private SQLite file before investigating.

Tests: `python -m unittest discover -s tests -p "test_scoutiq_written_export_recovery.py" -v`. Full suite: `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`.

Synthetic regression tests cover legacy digest compatibility, Windows line endings, changed source/data rejection, exact four-role lookup and export, and missing or wrong-role rejection. The actual Windows checkout and private catalogue require local acceptance. A line-ending mismatch is a plausible cause of the original failure, not proven without access to the local files.
