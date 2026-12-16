# ScoutIQ regression test alignment

Extract the installer to the repository root on feature/standalone-sqlite-storage.
Run `python install_regression_test_alignment.py --dry-run`, then `python install_regression_test_alignment.py`.
Only five existing test files change. No database, app source, or model changes. Original tests are backed up outside the repository.
The legacy overview installer is still checked against a representative supported input; the current overview and sidebar wiring are checked independently.
Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`.
If errors remain, share the final tracebacks. In particular, the recruitment editor mock now clicks the current button and must actually render the editor; failures are not suppressed.
