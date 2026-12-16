# Install the release preparation tools

Extract these files into the existing ScoutIQ repository root on `feature/final-release-preparation`. Use the working developer virtual environment (your `.venv-1`), with Streamlit stopped. This is tooling, not the 503.5 MB data archive.

```powershell
python scripts/update_release_readme.py
python -m unittest discover -s tests -p "test_scoutiq_release_builder.py" -v
python scripts/build_release.py
python scripts/build_release.py --build
```

The builder reruns the actual source and catalogue integrity checks, checks the explicit allowlist, and creates `dist/ScoutIQ-v1.0-local-test-<UTC timestamp>.zip`. It does not upload anything. Extract that archive into a NEW folder (e.g. `D:\ScoutIQ_Clean_Test`) and run Setup.bat then Launch_ScoutIQ.bat there. Follow `docs/RELEASE_INSTALL.md` for acceptance checks.

Do not commit `dist/`, either virtual environment, private databases or generated archives. The packaging scripts, allowlist, test, launchers, docs, requirements and updated README are intended for the branch. The code and data licensing notices are not modified by the builder. Licensing documentation is complete, but upstream data redistribution authority remains unverified; this is a local clean-install candidate, not a cleared public release. No actual data is included in this tooling ZIP.
