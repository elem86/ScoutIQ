# ScoutIQ portrait-free UI polish

Run `python scripts/install_ui_polish.py` from the repository root. The installer edits only the active v4 entry point and, if present, the legacy v3 entry point. It verifies the expected layout first, preserves LF/CRLF, and writes backups outside the repository. Rerunning is safe. If an unexpected layout is detected, it refuses to modify either app.

All player headers using the shared profile card now use the full card width, with no image or initials placeholder. Age confidence is a separate caption, and the Winger-specific explanation appears only for Wingers. The CSS adds teal, blue and amber accents to metric cards, page headings and sidebar navigation. Colors are decorative, not judgments of player quality. Native theme text colors and existing Plotly charts are retained. No portrait downloads, statistical calculations, source fingerprints, report databases or PDF generators are changed. The dormant portrait helper is intentionally retained in the signed evidence support modules to avoid invalidating the written report catalogue.

Tests: `python -m unittest discover -s tests -p "test_scoutiq_ui_polish.py" -v`. Review Profile, Similar Players, and Player Comparison at normal and narrow browser widths; check the age caption, written assessments, and weighted search. CSS selectors target current Streamlit markup and may need updating on future Streamlit versions.

This installer does not install the separate visual-analysis package or modify navigation. Commit the accepted weights, export fixes and UI polish before starting a new visual-analysis branch. If visual analysis has already been installed, inspect the diff before staging; do not discard existing work.
