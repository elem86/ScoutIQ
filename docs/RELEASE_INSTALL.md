# ScoutIQ v1.0.0 — Windows installation

This is the full-featured Windows distribution, using historical data and the deterministic report catalogue, not synthetic/demo data. Download the full package under Assets on [GitHub Releases](https://github.com/elem86/ScoutIQ/releases). See `DATA_LICENSE.md` for data attribution and terms.

## Install and run

1. Extract the ZIP into a new writable folder (for example `D:\ScoutIQ_Clean_Test`). Do not extract over your development checkout.
2. Install 64-bit Python 3.14 if necessary. Double-click `Setup.bat`. It creates a separate `.venv`, installs the pinned direct runtime dependencies via pip (internet required for this step), checks dependency consistency and validates the packaged data. No PostgreSQL or Ollama installation is required.
3. Double-click `Launch_ScoutIQ.bat`. ScoutIQ runs locally in the browser; after setup it should work without internet. Keep the terminal window open; Ctrl+C stops the app.
4. Saved watchlists, notes, squads and searches live in `data/processed/scoutiq_workspace.sqlite`, created automatically. Back this up with the app stopped. The archive starts without personal saved records. The launch script explicitly uses the extracted folder's local workspace.

## Clean-install acceptance

Use a fresh extracted folder and a fresh virtual environment. Stop PostgreSQL if it is safe to do so, exit Ollama, and test with the network disconnected after setup. Verify overview, player profile, reports and PDF export, comparisons, team/match history, position maps, playing-style maps, recruitment searches, saved searches, watchlist creation and notes, shadow squad assignment/edit, and persistence after restart. Check that the release has no personal workspace before first launch. If setup fails, preserve the error output.

The project owner reported successful clean-install and functional testing on Windows on December 19, 2026. Testing on additional independent machines has not been verified. Python and direct dependency versions come from the successful developer environment; transitive dependencies are resolved by pip and are not yet a fully locked dependency tree. The source inventory is static and the runtime check exercises only a sample of functionality. Optional portraits and unrelated research assets are not included in the audited runtime files. Repeat installation and runtime checks for future release versions.
