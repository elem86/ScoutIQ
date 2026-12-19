# ScoutIQ

Data-driven football scouting, recruitment and talent identification platform.

ScoutIQ is an independent, offline-first football analytics project. It combines recorded player performance, position-specific statistical benchmarking and machine learning with practical scouting and recruitment workflows.

## Features

- Player search, position maps, career and match history, statistical profiles and comparisons.
- Position-specific player similarity, playing-style maps and recruitment searches, including offline natural-language criteria.
- Team profiles, watchlists and shadow squads.
- Evidence-linked written statistical assessments and PDF exports.
- A single evidence-linked scouting assessment per available player/competition/season/role, with consistent statistical PDF exports. No live language model required.

## Application screenshots

### Recruitment Assistant

Describe the desired player in football language, review the interpreted statistical criteria, and rank eligible candidates. This example searches for centre-backs with strong ball progression.

[![Recruitment Assistant — request, criteria and ranked results](docs/screenshots/recruitment-assistant.webp)](docs/screenshots/recruitment-assistant.webp)

### Player analysis

| Player profile | Player comparison |
| --- | --- |
| [![Role-specific player profile](docs/screenshots/player-profile.webp)](docs/screenshots/player-profile.webp) | [![Side-by-side player comparison](docs/screenshots/player-comparison.webp)](docs/screenshots/player-comparison.webp) |

### Recruitment workspace and reports

| Shadow squad | Scouting assessment |
| --- | --- |
| [![Shadow squad formation and depth](docs/screenshots/shadow-squad.webp)](docs/screenshots/shadow-squad.webp) | [![Evidence-linked scouting assessment](docs/screenshots/scouting-report.webp)](docs/screenshots/scouting-report.webp) |

Screenshots show the local application using historical OpenPlay data. The recruitment image combines two captures of the same search without changing any values. Click a screenshot to enlarge it.

## Data and analytical coverage

The research snapshot covers seasons 2018/19–2025/26 where available. The report-preparation run produced 51,746 player/competition/season/role statistical records and 10,775 readable AI drafts (one failed AI attempt). These are profile counts, not unique players. Screening flagged 9,197 AI drafts and did not flag 1,578. Flags are heuristics, not verified factual errors. Because semantic validation remains incomplete, the AI drafts are retained privately for research and excluded from the application and PDF exports. The application uses the existing deterministic v2.1 catalogue where exact matching assessments are available. Independent football validation remains outstanding.

Benchmarks use the same recorded role and season across covered leagues, generally with peers having at least 900 positional minutes and at least ten valid metric values. Percentiles are descriptive statistical ranks, not ability scores. No league-strength adjustment is implied. Position maps count recorded match roles, not in-match movement. Video-review prompts are suggestions rather than observed scouting findings.

## Windows installation (full release candidate)

Extract the local release ZIP to a new writable folder. Install 64-bit Python 3.14 if needed, run `Setup.bat` once (internet required for pip), then double-click `Launch_ScoutIQ.bat`. The application runs locally in your browser. No PostgreSQL server, Ollama or model training is needed at runtime. See [installation and clean-install testing](docs/RELEASE_INSTALL.md).

The full local test archive includes the 25 audited runtime artifacts, including the matching deterministic report catalogue; it excludes private recruitment workspaces, raw inputs and unvalidated AI drafts. A plain Git checkout does not contain these ignored data files. See [DATA_LICENSE.md](DATA_LICENSE.md) for third-party attribution and terms.

<!-- scoutiq-local-release-preparation -->

## Running locally (development checkout)

Use a compatible Python virtual environment and install the project requirements. On Windows, from the project root:

```powershell
python -m pip install -r requirements-pipeline.txt -r requirements-streamlit.txt
python -m streamlit run streamlit_app_v4.py
```

The development checkout requires the matching local data and pretrained model/catalogue artifacts. Watchlists, shadow squads and saved searches use SQLite, automatically created under `data/processed/scoutiq_workspace.sqlite` on first use; no PostgreSQL service or password is required for those features. These are not automatically installed by Git clone. See the existing project documentation under `docs/` for data and analysis workflows. Do not put passwords, scout notes or private checkpoints in Git.

The intended v1.0 distribution is one full-featured release with matching runtime assets, database initialization and simplified launch instructions. A complete download-and-run package has not yet been released or clean-install tested.

## Existing recruitment workspace

Existing PostgreSQL users can transfer their saved watchlists, notes, shadow squads and search templates once using `python scripts/migrate_recruitment_workspace.py` (preview), then `python scripts/migrate_recruitment_workspace.py --apply`. Use the original PostgreSQL connection credentials for this optional migration only. It refuses to overwrite nonempty SQLite storage and never changes the PostgreSQL source. Run before creating new saved records. PostgreSQL may still be used for historical ETL/development.

## Data attribution

Historical football data used in the research snapshot is from **openplay (Noah Bair)**, original repository: https://github.com/nlbair/openplay, release `data-v0.1.0` (dataset v0.1.0).

The upstream package documentation declares the data license as **Creative Commons Attribution 4.0 International (CC BY 4.0)**: https://creativecommons.org/licenses/by/4.0/.

Supporting upstream documentation: https://github.com/nlbair/openplay-py and https://github.com/nlbair/openplay-r.

ScoutIQ modifies the source through cleaning, aggregation, feature engineering, positional profiling, statistical benchmarking, machine learning and generated narratives. ScoutIQ is not affiliated with or endorsed by OpenPlay or Noah Bair. See [DATA_LICENSE.md](DATA_LICENSE.md) for source credits and applicable terms.

## License

ScoutIQ application code is licensed under the [MIT License](LICENSE). This does not grant rights to third-party datasets, model weights or other third-party assets. Their own terms apply.

<!-- scoutiq-single-report-policy -->

<!-- scoutiq-standalone-sqlite-v1 -->
