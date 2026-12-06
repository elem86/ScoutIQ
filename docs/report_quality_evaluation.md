# ScoutIQ offline scouting report quality evaluation

Run from the project root after the existing batch finishes. This additive package does not change the original report scripts, application, models, database or source-signature files. No network/model calls. Input: `data/processed/scoutiq_report_preparation/reports_private.sqlite`. The script opens it with SQLite `mode=ro` and `query_only`. Outputs go into a new timestamped `quality/` subfolder beneath the existing ignored report preparation directory. Do not commit or publish player-level files. Only aggregate summaries should be shared.

```powershell
python -m unittest discover -s tests -p "test_scoutiq_report_quality.py" -v
python scripts/evaluate_scouting_reports.py
```

The evaluator requires the original report-prep-1 Python module and qualitative-v2 checkpoint marker. Default model is `qwen2.5:7b`; a unique successful model digest is selected, or use `--digest` if multiple exist. It checks all stored deterministic reports against their saved evidence and reruns the original deterministic function, not the upstream percentile pipeline. It screens all successful AI drafts for heuristic language risk, missing benchmark mentions, opposite directional extremes, sample caveat omissions, and exact normalized paragraph repetition. These are diagnostic flags, not factual findings. Wording can be legitimate in a recommendation or negated statement. Unflagged text may still be wrong. No automatic approvals.

Outputs:
- `quality_summary.json`: aggregate counts, coverage, flag and repetition counts, review sample composition; share this first.
- `screening_private.csv`: per-profile screening flags, private.
- `manual_review_private.csv`: 50 or fewer successful drafts, their deterministic counterparts, stored evidence, common context and limitations. One profile per available role/sample stratum, then up to 50 with additional risk-prioritized profiles. Do not estimate a population factual-error rate from this mixed sample.
- `review_manifest_private.json`: mapping of A/B labels to sources and exact identities. Keep private; don't open while scoring if possible. A/B labeling reduces order bias but does not guarantee blinding because prose and numeric evidence differ.

## Manual rubric

Open the CSV locally in a spreadsheet application; enable text wrapping, freeze the header, and read each A/B section against the evidence. Keep the original file and make a copy in the same directory (e.g. `manual_review_scored_private.csv`). Leave identity columns unchanged. Score both A and B separately on all seven fields. 0 = unacceptable, 1 = poor, 2 = adequate with revisions, 3 = good, 4 = excellent. Use the same scale for both. For a row that you have not yet completed, leave score fields blank. No partial scores are aggregated.

| Criterion | Weight | Review guidance |
|---|---:|---|
| accuracy | 30 | Raw percentile direction and actual numerical evidence, including lower-is-preferred metrics |
| supported_claims | 25 | No ungrounded technical, tactical, physical or mental claims |
| football_analysis | 15 | Meaningful, contextual statistical interpretation, not generic paraphrasing |
| position_specificity | 10 | Appropriate for this recorded role and season |
| video_usefulness | 10 | Specific actionable questions, not invented observations |
| writing_style | 5 | Clear, concise, professional and non-repetitive |
| sample_awareness | 5 | Appropriate caution for exposure, missing values and team context |

Set `A_critical_error` and `B_critical_error` to `yes` or `no`: any materially false or unsupported factual claim, incorrect identity, reversed metric interpretation, or invented scouting observation is a critical error. It disqualifies the report from approval regardless of its numerical score. Set `preferred` to `A`, `B`, `TIE` or `NEITHER` (neither is suitable). Write specific error patterns and useful phrasing in `review_notes` locally. Shared context and limitations apply to both reports: assess whether each narrative respects them, not whether it repeats every shared line.

After saving as CSV UTF-8 (comma separated), run using the exact path printed by the evaluator:

```powershell
python scripts/evaluate_scouting_reports.py --review-results "data/processed/scoutiq_report_preparation/quality/<timestamp>/manual_review_scored_private.csv"
```

This writes `manual_review_summary.json` with paired mean scores, critical error counts, preferences, per-criterion means and separate selection-group summaries. Send only that summary. The scorer checks review identities, missing/duplicate rows, score ranges and verdict values. Reports remain unapproved; the summary is for selecting improvements, not release approval. Partial reviews can be scored again when completed.
