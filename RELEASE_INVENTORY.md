# ScoutIQ release preparation — step 1

Extract into the ScoutIQ project root on `feature/final-release-preparation`.
Use the same virtual environment that successfully runs the app.

```powershell
python scripts/audit_release_runtime.py
```

The script writes `dist/scoutiq_release_inventory.json` (the `dist/` directory is ignored by Git). Share that JSON report, not the data files. The report contains relative paths, sizes, dependency versions, integrity check outcomes and Git metadata; it does not export player data, scout notes or passwords. Review it before sharing. The script reads the selected deterministic report catalogue in read-only mode and validates existing startup manifests and source signatures. The workspace database is not opened. It does not copy, train, regenerate or upload assets. An exit code of 1 indicates a missing/unsafe artifact or failed/review-required check; the JSON is still useful for diagnosis.

The listed artifacts are release *candidates*, not authorized release assets. Data redistribution and third-party rights remain unresolved. Current tracked file checks do not audit Git history. Static import discovery is preliminary; final clean-install and full feature tests are still required.
