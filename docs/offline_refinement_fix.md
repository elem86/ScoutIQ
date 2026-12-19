# Qualitative refinement v2

Additive fix for the original prompt's conflicting numeric input and no-digit output restriction. Do not replace `src/scoutiq_report_batch.py`: the deterministic source signature includes its contents. The new script verifies the existing signature and completed catalogue, then retries failed rows for the same local model digest. It preserves deterministic evidence and drafts, and records the refinement prompt revision in SQLite metadata. It refuses to mix successful drafts from different prompt revisions. Earlier error rows are replaced on retry. No LLM response is approved automatically.

Run from the project root after the old job has stopped:

```powershell
python -m unittest discover -s tests -p "test_scoutiq_report_refinement.py" -v
python scripts/resume_scouting_reports.py --model qwen2.5:7b --limit 5 --budget-minutes 10
python scripts/resume_scouting_reports.py --model qwen2.5:7b --limit 500 --budget-minutes 90
```

The second run skips successful pilot drafts. Use the new resume script for all subsequent refinements. A successful result means `needs_review`, not fact-checked or approved. Numeric evidence remains in the private deterministic store; the model sees qualitative bands, direction-aware interpretations, sample caveats and video topics only. The digit guard remains active; failures now identify the section and failure type. No raw rejected text is logged. This is a formatting safeguard, not semantic validation. The original 51,746-report catalogue must remain private. Live inference is not tested by the mocked unit tests.
