# ScoutIQ scouting intelligence 2.1

Additive update. Retain all v1/v2 files and private reports. No LLM, no new package dependency, no changes to the Streamlit app, models, PostgreSQL or positional benchmark.

## Run

From the project root, activate the existing virtual environment:

```powershell
python -m unittest discover -s tests -p "test_scoutiq_report_intelligence_v21.py" -v
python scripts/refine_scouting_intelligence.py
```

The script selects the latest timestamped `intelligence_v2/*/reports_v2_private.sqlite`. To choose a different completed snapshot, pass `--source` with its actual path. Do not run the v2 build script again merely to refine wording. v2.1 reads the saved v2 evidence, not the current raw dataset. If the source dataset changes, rebuild v2 from the verified upstream catalogue before refining again.

## Changes

- Group related metric observations into paragraphs and prevent repeated measurement families across overview, strengths and investigation. Scoring/expected-scoring aliases and advanced distribution/progression are grouped; materially different actual-minus-expected differences are still permitted in context. Video questions can refer to the same metrics as the narrative.
- Standalone percentile extremes stay at 80/20. Curated volume/efficiency contrasts allow 80/30 or 30/80; the additional moderate-low band is described as below median, not as bottom 20%. The winger triple uses high completed-dribble output, <=30th percentile efficiency and high dispossessions.
- Zero adverse events in fewer than 180 positional minutes are moved out of strengths/overview/investigation and described as insufficient evidence of reliability. Ratios retain v2 minimum attempts and peer requirements.
- Narrative omits most raw numerical references; all claims retain rule and metric IDs, and exact evidence remains in the catalogue for a future supporting-statistics panel. Actual-minus-expected values and sample minutes stay in text.
- Preserve existing caveats and role priorities. No independent scouting ability or future potential claims.

## Output

`data/processed/scoutiq_report_preparation/intelligence_v21/<timestamp>/`

- `reports_v21_private.sqlite`: completed catalogue (published from staging only after checks).
- `intelligence_summary.json`: aggregate counts and source/engine fingerprints.
- `original_review_v21_private.csv`, `unseen_review_v21_private.csv`: same review cases if corresponding v2 review files exist. Missing review CSVs result in zero count, not a new sample.

The original v2 database is opened read-only and checked with SHA-256 before and after regeneration. Stored evidence is copied exactly and compared across all keys. A failed build does not produce a completed catalogue. The 100 review profiles supplied earlier were exercised in the development environment from exported evidence; original ML metadata and full local database were not available. Automated checks are not semantic or independent match-data validation. The full catalogue still needs local execution.

## Git

Stay on `feature/scouting-reports` until PDF acceptance and branch separation are resolved. Keep the entire report preparation output directory excluded; do not commit private databases, review CSVs or player records. Commit the five new code/docs files only in the appropriate AI/report feature commit after review.
