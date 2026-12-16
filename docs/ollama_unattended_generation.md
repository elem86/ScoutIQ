# Unattended ScoutIQ report generation (Windows)

This patch extends the existing recruitment-priority resume workflow. It does not change the signed report sources, prompt, model, SQLite schema or chosen profiles. Stop the previous process with Ctrl+C before installing; run only one generation process per checkpoint.

With the laptop connected to AC and lid open, resume from the repository root:

```powershell
python scripts/resume_scouting_reports.py --model qwen2.5:7b --strategy recruitment --limit 10000 --budget-minutes 1440 --request-timeout 240 --keep-display-awake
```

The script uses a temporary Windows thread execution-state request while generating and exporting. The default keeps the system awake without forcing the display on. `--keep-display-awake` requests both system and display activity; `--allow-sleep` disables the request. Dry runs do not set a power request or contact Ollama. The request is cleared when the process exits normally or via Ctrl+C. It does not override manual sleep, lid closure, critical battery or all OEM power controls.

`--request-timeout` defaults to 240 seconds (allowed 10–900). A transient timeout or connection failure gets one retry by default, after 15 seconds, if the remaining processing budget permits. `--timeout-retries 0` disables this; `2` permits one additional retry after 30 seconds. HTTP errors and validation failures are not blindly retried. A failed profile is still eligible for a later resume. Three consecutive unsuccessful profiles still halt the run, avoiding endless retries when Ollama or its GPU runner is broken. The script prints timestamps and records elapsed time including any retry in the existing seconds column; averages after retries may include retry overhead. The per-request network timeout is not an absolute guarantee of total execution time.

Successful drafts are skipped as before, and the live installed model digest and existing source signature are checked. No Ollama prompt or generation options change.

Test locally (PowerShell):

```powershell
python -m unittest discover -s tests -p 'test_scoutiq_report_*.py' -v
python -m unittest discover -s tests -p 'test_scoutiq_resume_signature.py' -v
```

To inspect the Windows request while the batch runs, open another PowerShell terminal and use `powercfg /requests` (elevated if required). For debugging, retain the exact timestamped error and inspect Ollama's local logs in `%LOCALAPPDATA%\Ollama` if present. Keep cooling vents clear; do not leave a heavily loaded laptop in an enclosed space. The Linux-based automated tests simulate Windows power API and network failures. Actual Windows idle behavior and Ollama GPU stability must be verified on the laptop.
