# ScoutIQ Scouting Intelligence Library v2

## Installation and execution
Extract the five additive files into the project root, on `feature/scouting-reports`. Do not overwrite v1 source files or generated reports. No packages or Ollama calls are needed beyond the existing report-preparation dependencies.

```powershell
python -m unittest discover -s tests -p "test_scoutiq_report_intelligence.py" -v
python scripts/build_scouting_intelligence.py
```

Expected: 14 new tests pass. The full reconstructed v4.4 + report preparation/refinement/quality suite has 155 tests (one opt-in database test skipped); a local suite may differ because nine original PDF tests were previously absent. Do not treat the total alone as acceptance.

The original source database is opened read-only. Its stored source signature must match the original input data and code; the job recomputes the existing midranks from the recorded-role raw table, compares every legacy evidence value, peer count, direction and exact identity, and fails closed on a difference. Do not delete the old database or bypass the signature check. Additional role-relevant metrics are calculated using the existing registry, not new models. Ratio interpretations require recorded attempts and successes that reproduce the rate (20 pass attempts; 10 other attempts). Missing counts remain unavailable. `context` metrics describe workload; errors, cards and failed claims never become evidence of ability just because event frequency is low. Matched non-penalty goals versus non-penalty xG and assists versus xA differences are descriptive, selected at >=450 minutes and >=0.10 absolute difference per 90; no claim of skill or future performance follows. The main peer benchmark remains same role/season, all covered leagues, >=900 positional minutes, at least 10 finite peer values.

The library defines 59 metric entries, 51 used by at least one current role. It includes 28 role-gated pair definitions, with high/high, high/low, low/high and low/low branch configurations, and 51 active video prompts. The branch counts describe possible rule paths, not independent hand-authored or validated reports; some never trigger because metrics are correlated or absent. Pair threshold 80/20 and prioritization order are author-chosen heuristics, not fitted models. A limited exposure caveat is attached to every profile below 900 minutes. Each generated factual claim is accompanied by its rule ID and metric references. No unreviewed LLM drafts are used in v2. No independent semantic validation is claimed. Some prose remains templated, and context such as team possession, shot quality conceded and off-ball tracking is unavailable. This is statistical decision support, not a video scouting observation.

## Output
A new timestamped run directory is created within `data/processed/scoutiq_report_preparation/intelligence_v2/`:

- `reports_v2_private.sqlite`: final only after complete regeneration and checks, with evidence, prose, linked claims, and version/engine fingerprint.
- `intelligence_summary.json`: aggregate counts, legacy comparison checks, rule usage, role coverage, paired-pattern coverage, and review counts. Share this summary only.
- `original_review_v2_private.csv`: old versus new reports for the original diagnostic sample (if present). Latest `quality/*/manual_review_private.csv` is selected automatically; specify `--review-csv PATH` if needed.
- `unseen_review_v2_private.csv`: stratified sample of 50 profiles excluding every existing LLM sample and the original diagnostic review; this is diagnostic, not an unbiased statistical sample. `--unseen-limit` can change sample size.

The old 51,746 deterministic reports and 498 AI drafts are unchanged. No PostgreSQL changes. If interrupted, an incomplete `reports_building_private.sqlite` may remain in its run folder; it must not be used as a completed catalogue. Run again to create a new run. The job is not checkpointed because it does not call a model. If no original review CSV is located, original review count is zero; provide the path explicitly and rerun. Player-level outputs must remain private and out of Git.

## Review and release gates
First verify that the summary shows exactly 51,746 profiles and zero legacy parity errors (any mismatch aborts), all nine roles, original review count 50 and unseen count 50, limited profiles equal limited with caveat, and positive combined-pattern coverage. Compare v1 versus v2 coverage without forcing pairs onto profiles without meaningful evidence. Review original and unseen examples with the seven-criterion rubric; unsupported material claims disqualify. Aggregate structural checks are not independent factual verification. Do not integrate into the application or PDFs until review. Independent human scoring, input source usage rights and final PDF tests remain open.

Keep branch `feature/scouting-reports` until original PDF acceptance and separate commits are organized. Do not stage the whole project. Keep all generated reports and review files excluded.
