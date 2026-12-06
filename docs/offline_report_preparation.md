# Offline report preparation (experimental, before UI integration)

Additive files only; do not replace the v4.4 application. Complete PDF acceptance before committing and merging its feature branch. This script uses the verified nine-role release and exact four-part recorded-position source already required by v4.4; no models are trained and PostgreSQL is untouched.

From the project root in the existing virtual environment:

```powershell
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python scripts/prepare_scouting_reports.py
```

The second command generates deterministic assessments for all positive-minute mapped profiles with available exact source data, including non-ML-ready profiles. It does not need Ollama and may be much faster than an hour. It uses selected positional metrics plus a small additional rule library; it does not claim to implement hundreds of reviewed rules yet. Percentiles use the recruitment search metric calculator, fixed same role/season benchmark across available competitions, peer minutes >=900, at least ten finite peers, empirical midrank, and ratio minimum attempts. Values and direction are kept as evidence. Raw counts are not equated to ability. Some recomputed metrics may differ from older raw-feature display values; parity audit belongs to the next validation stage.

Optional genuine offline AI: install Ollama from https://ollama.com/download/windows, start it and pull the local model:

```powershell
ollama pull qwen2.5:7b
ollama list
python scripts/prepare_scouting_reports.py --model qwen2.5:7b --limit 500 --budget-minutes 90
```

Use only a downloaded local model, not a cloud model. The Python client calls localhost with proxy disabled; no player name, ID, club, scout notes or personal identifiers are included in its request. Set Ollama to local-only mode if supported. The model gets selected statistical evidence, role and sample-size category. AI prose excludes digits (numbers are available in the deterministic report and evidence), so an invalid numerical draft is rejected, but unsupported qualitative claims remain possible. Every AI draft is explicitly marked needs_review. No draft is approved, shown in Streamlit or exported to PDF automatically. GPU acceleration and actual speed depend on your installation. Time budget applies to new AI requests per run, not installation, download, evidence preparation or final export; an outstanding request may finish late. Script stops after 3 consecutive failed requests. Run the same command again to resume; completed drafts for the same model digest are skipped. Press Ctrl+C once to stop and retain committed checkpoints. Run one job at a time. Never change source inputs while a job runs. If source signatures change, choose a new `--output` directory under ignored local data instead of replacing old results.

Outputs: `data/processed/scoutiq_report_preparation/` (private). `reports_private.sqlite` is the checkpoint with all deterministic reports, evidence, and AI attempts. `review_private.csv` is a balanced 50-profile review sample plus all successful AI drafts for the chosen model; an earlier review file is renamed before replacing it so notes aren't lost. `summary.json` contains aggregate counts and model timing. Inspect aggregate summary before sharing; do not commit or share player-level evidence, reports, or database artifacts. Keep all output and downloaded model files outside tracked files. This script does not create a public release or resolve usage rights.

Review each selected report against its evidence: identity and role, numerical claims, raw percentile direction, limited minutes, archetype warning, unsupported qualitative assertions, video suggestions. Only approved wording can be considered for future application integration. For full validation, check representative profiles across nine positions, seasons and minutes ranges. Current tests are synthetic/mocked, not a live LLM or real-data evaluation.
