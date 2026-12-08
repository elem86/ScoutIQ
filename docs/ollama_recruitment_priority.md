# Recruitment-prioritized offline report generation

Install by extracting at the repository root, overwriting `scripts/resume_scouting_reports.py` and the existing signature regression test if present. Other files are additive. No installer, database migration or new dependencies. This update preserves the original report-prep-1 signature inputs, qualitative-v2 prompt, existing SQLite data and live model-digest verification. Never edit stored signatures to force compatibility. Run only one generator at a time; stop the previous run with Ctrl+C before changing strategies. Checkpoints are committed after each attempt. Keep all data, generated reports, logs and model files private and untracked.

## Preview first

```powershell
python scripts/resume_scouting_reports.py --model qwen2.5:7b --strategy recruitment --limit 10000 --dry-run
```

Dry run verifies the existing checkpoint against the current exact data and accepted Python line-ending variants. It loads the current verified ScoutIQ catalogue for conservative age matching (exact four-part identity and positional minutes), and reads the private checkpoint in SQLite read-only mode. It never requests Ollama, edits the checkpoint or exports player data. The console prints aggregate planned seasons, roles, minutes, ML-ready coverage, previous successful drafts inside/outside the plan, errors and estimated remaining hours based on measured successful durations. If multiple stored model digests exist, completion is shown separately; the live installed digest is verified only on a real run. Estimated time excludes retries and overhead. Age metadata is a scheduling aid, not new report evidence or a current real-world age. Unknown or unmatched ages do not qualify for the youth tier. Keep data/catalogue and options unchanged when resuming. If age metadata loading is unavailable, use `--no-age-priority` consistently on both preview and generation; the youth tier will be empty.

## Generate

```powershell
python scripts/resume_scouting_reports.py --model qwen2.5:7b --strategy recruitment --limit 10000 --budget-minutes 720
```

The limit is a **cumulative selected-profile target within this strategy**, not the count of new drafts or total successful drafts across strategies. Successfully refined profiles for the same model and digest are skipped; successful drafts outside this plan remain untouched. Failed attempts may be retried on a subsequent invocation. The original prompt-version guard is retained; incompatible existing successful drafts stop the run rather than being overwritten. The 720-minute budget is per invocation and excludes selection, source verification and export; an in-flight request or final export may take additional time. Maximum 1440 minutes per invocation. Ctrl+C retains committed drafts; normal exit exports the existing private review CSV and summary, which may take longer for large collections. No automatic loop or scheduled job is created.

## Strategies

- `balanced`: original role/sample round-robin sampler, unchanged target selection; default 500. Existing commands without `--strategy` continue to use this method.
- `recruitment`: default 10,000. Ordered tiers: latest recorded season >=900 minutes; latest season 450–899 and conservative season-start age <=23; immediately preceding season >=900; earlier seasons >=900; remaining 450–899; below 450. Within a tier, more recent seasons first, then round-robin across recorded roles, more minutes first within each role, deterministic SHA256 tie breaks. Selection includes descriptive-only profiles; ML eligibility is reported, not required.
- `latest`: latest recorded season only, same priority ordering; default all profiles in that season.
- `all`: recruitment ordering across the whole historical catalogue; default all profiles. An explicit `--limit` caps any strategy. Increasing the limit with unchanged inputs and options extends the same deterministic ordering.

The latest season is derived from the stored report evidence, not assumed to be the current calendar season. Historical coverage may be partial. No position quota is guaranteed if a tier has no profiles for that role.

## Verification

```powershell
python -m unittest discover -s tests -p "test_scoutiq*priority*.py" -v
python -m unittest discover -s tests -p "test_scoutiq_resume_signature.py" -v
```

Synthetic SQLite and mocked model/CLI tests verify tier order, exact evidence identity, conservative age bounds, role balancing, stable prefixes, original balanced delegation, preserved successes, digest isolation, prompt compatibility, failed retries, time budget and read-only dry-run. Actual catalogue and Ollama are not available in the package build environment. Review the dry-run counts locally before starting. AI drafts remain `needs_review`; the deterministic v2.1 application catalogue is unchanged. Draft generation is not model training and does not improve the recruitment interpreter automatically.
