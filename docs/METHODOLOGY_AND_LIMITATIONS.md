# ScoutIQ — Methodology and limitations

**Scope:** v1.0 release candidate | December 2026

## 1. Research and application objective

Support evidence-led football recruitment through historical player performance profiles, comparable role-specific metrics, interpretable playing-style groups, similarity retrieval and practical shortlisting. The product assists scouts rather than replacing video analysis or predicting player development.

## 2. Data provenance and ETL

The historical source is OpenPlay, Noah Bair, dataset v0.1.0 (`data-v0.1.0`), five major European domestic leagues. The original dataset was obtained while available; as of December 23, 2026, its original published release is inaccessible. Research uses a retained local snapshot, with SHA-256 checks to validate cached raw artifacts. The OpenPlay R and Python client packages do not supply a replacement for the full dataset. Cleaning applies explicit exclusions for missing identity, invalid minutes and documented match-level issues; unresolved non-identical duplicate keys stop execution rather than silently selecting a row. Valid zero-minute appearances are retained in season-level totals but positive minutes are required for recorded-position rates. Missing matches are not zero performance. Provider passing accuracy is recomputed from counts; referential integrity and aggregates are reconciled. PostgreSQL supported development ETL; the application now uses local analytical files and SQLite for editable recruitment workspaces.

Historical age is calculated at July 1 of the season-start year when accepted birth-date evidence exists; estimated birth-year ranges remain uncertain and age filters apply conservative handling. Historical age is not current age. Heights and weights are source snapshots, not historical or verified physical profiles. Known ended careers may be excluded from candidate searches, but current transfer status is not verified.

## 2.1 Development database and transition to standalone storage

ScoutIQ originally used a local PostgreSQL relational database during the research and development phase. pgAdmin 4 was the database administration interface (not the database engine). Python, SQL and Jupyter notebooks supported the data audit, cleaning, database setup, exploratory analysis, metadata enrichment and feature engineering. PostgreSQL stored the cleaned relational data and supported reconciliation of ETL results, including row counts, selected event totals, minutes and appearances. The original recruitment workspace also used PostgreSQL for saved lists, notes, squad plans and search templates.

The standalone release deliberately removes the requirement to install, configure or run PostgreSQL and pgAdmin 4. This is a deployment and persistence redesign, not a replacement of the analytical methodology. The historical analytical database remains useful for development; the release reads the matching precomputed analytical files rather than importing the entire PostgreSQL database into SQLite.

| Storage layer | Format / tool | Purpose |
|---|---|---|
| Historical development | PostgreSQL, administered through pgAdmin 4 | Relational data exploration, ETL verification, historical development and legacy recruitment storage |
| Final analytical runtime | Local Parquet and CSV files | Cleaned match data, recorded-position features, similarity index, feature registries and provenance checks |
| Statistical assessment catalogue | Read-only SQLite (`reports_v21_private.sqlite`) | Precomputed evidence-linked written assessments, verified against matching sources |
| Editable recruitment workspace | SQLite (`data/processed/scoutiq_workspace.sqlite`) | Watchlists, entries and notes, shadow squads and saved search templates |

The workspace uses Python's built-in `sqlite3`, creates its schema automatically on first use and supports foreign-key enforcement, unique names/keys, JSON validation and transactional writes. It is intended for a local single-user installation, not a shared multi-user database service. A new installation starts with a fresh workspace, not the developer's personal scouting records. The optional `SCOUTIQ_WORKSPACE_DB` environment variable can select a different workspace file.

An optional one-time migration script, `scripts/migrate_recruitment_workspace.py`, previews counts from the existing PostgreSQL recruitment schema and imports records only with `--apply` into an empty SQLite workspace. It uses a read-only PostgreSQL snapshot, preserves IDs, notes, timestamps, JSON settings and squad revisions, checks imported row counts and foreign keys, and refuses repeat imports or nonempty targets. The original PostgreSQL database remains unchanged. The migration does not copy analytical tables, trained models or report catalogues. Existing users should back up their workspaces before migration; new users need no migration. The PostgreSQL connector is retained for optional legacy migration and development, not normal application use.

## 2.2 Application architecture and deployment rationale

The Streamlit interface uses pandas, NumPy and the local analytical artifacts to present searchable profiles, comparisons, PCA maps and recruitment results; Plotly supports interactive visualizations and ReportLab supports PDF exports. Model training and large batch report generation are separate development activities; startup loads verified existing outputs. The runtime data inventory contains 25 artifacts totaling 503.5 MB (decimal, uncompressed file sizes), excluding the user's workspace and archived AI drafts. The release builder packages an explicit allowlist; the Windows setup installs runtime dependencies into a local environment and the launcher starts the application in a browser. Internet access is needed to install dependencies initially, not for normal local usage. No PostgreSQL service, pgAdmin 4, Ollama, API key or embedded LLM is required at runtime.

The design trades centralized multi-user collaboration and unrestricted language-model interpretation for simpler installation, local ownership of scouting notes, reproducible analytical inputs and a smaller runtime footprint. Technical integrity checks, local functional testing and clean-install testing (confirmed by the project owner on December 19, 2026) are distinct from independent football validation.

## 3. Observed-position features

The exact identity is `(comp, season, player_id, position_group_observed)`. Recorded match roles, not continuous tracking, determine positional buckets. Do not infer missing substitute roles. Winger combines ML/MR/AML/AMR/FWL/FWR; DL/DR full-backs and DML/DMR wide defensive roles remain separate. Rates and efficiency are calculated from aggregated counts rather than averages of individual rates.

For positive minutes M and event count E, per-90 output = 90 × E / M. Efficiency = 100 × successful events / attempts. The benchmark pass accuracy requires at least 20 pass attempts; other registered efficiency metrics generally require 10 relevant attempts. Undefined or missing evidence stays missing. The underlying minutes are recorded expanded playing time, so comparisons use the same provider convention.

## 4. Descriptive percentiles and recruitment fit

For recruitment, reference peers share the recorded role and season across covered leagues, have at least 900 positional minutes and at least 10 finite values for the statistic. Numeric midrank percentiles are calculated before candidate filtering. Candidate age, competition and minutes filters do not change the benchmark. Some comparison views explicitly offer own-competition benchmarks; the interface should label the selected scope. Lower event counts are preferred only when appropriate to the chosen requirement, e.g. fewer dispossessions.

Top q% requires numeric percentile >= 100 − q; bottom q% requires percentile <= q. Ties may change the number qualifying. Multiple mandatory requirements are ANDed; missing percentile evidence fails the relevant requirement. Weighted recruitment fit uses a directional utility u: percentile p for higher, 100 − p for lower, or 100 minus the distance in percentile points to the nearest point in a chosen target range (100 inside). Fit = sum(w × u) / sum(w), with positive user weights. Missing weighted evidence excludes the profile, not silent reweighting. This is a descriptive preference match, not probability, market suitability or ability.

## 5. Unsupervised learning and retrieval

Model features are selected within role, with redundancy and coverage checks. Notebook 17 uses complete cases and fits clipping bounds, standardization and PCA on historical standard training records before 2024/25. Standard holdout starts at 2024/25; emerging records with 450–899 positional minutes are transformed only. Previously inspected historical holdout data are not an untouched test, and repeated players may appear across splits.

Notebook 18A compares K-means on standardized and PCA representations, k=2–6, 10 initializations, seed 42. Model selection uses training silhouette, cluster size and stability measured using adjusted Rand index across five 80% distinct-training-player subsamples. Minimum training cluster size is max(20, ceil(5% of training records)); preferred stability ARI >= 0.65 and silhouette >= 0.10. Provisional fallback candidates require review. Clusters are role-local statistical groupings, not positions, talent grades or guaranteed tactical roles.

Equal-weight RMS similarity = sqrt(mean((z_reference − z_candidate)^2)) across the chosen role-specific standardized features. Exclude the reference player, apply candidate eligibility and deduplicate to the latest eligible candidate season before ranking for the standard similarity workflow. Explain squared-distance contributions as each squared difference divided by their sum (unless zero). Lower distance means closer statistical profile in that feature space, not better player quality. Custom weights change the user's similarity preference, not the fitted clustering model. The Winger model deliberately retains its eight-feature clustering and PCA representation while using eleven standardized features for retrieval; other eight roles retain their established representations.

PCA maps visualize saved component scores, not full-space RMS distances. Components are role-specific, signs arbitrary, and changing filters does not refit PCA. Do not compare axes or absolute distances across roles. Cluster names remain descriptive and provisional until independent football review.

## 6. Recruitment assistant and written assessments

The assistant is a local deterministic English-language interpreter, combining role aliases, curated football vocabulary, contextual rules and limited spelling/compositional handling. It proposes existing metric IDs, role, season and candidate constraints. New criteria normally default to a mandatory best 20% in their selected direction; users can edit or remove thresholds (0 means ranking preference only). It flags unsupported requirements and asks users to review the full plan before ranking. It does not create statistics or call a runtime LLM. Ambiguous language, negation, conditional logic and unsupported concepts may still require manual edits. No inferred footedness, strength, pace, pressing, off-ball movement or mentality from unrelated event counts.

Deterministic v2.1 assessments read a completed read-only SQLite catalogue with an exact source signature and four-part identity/minutes match. Sections cover overview, strengths, investigation, context, video review and limitations. The rules group correlated metric families, interpret 80/20 percentile extremes and selected volume-efficiency contrasts (80/30 or 30/80), and caution about sparse events. Zero adverse events below 180 minutes are insufficient evidence of reliability. Claims retain linked metric IDs; evidence includes values, peer counts and attempts where applicable. Video questions are suggested checks, not observed footage findings. The PDF uses the same assessment when available. Unvalidated generative drafts are archived privately and not used in the application.

## 7. Evaluation and validation boundaries

Technical verification covers data keys, aggregation, source fingerprints, exact profile matching, regression tests, filters, duplicate handling, missingness, local workspace persistence and reports. Notebook 19B measures historical self-retrieval and feature sensitivity, not recruitment success. The 11-feature Winger choice is exploratory (see `ANALYTICAL_FINDINGS.md`). Automated report screening flags possible risk, not factual-error rates. Independent scout/footage validation remains deferred. No claim is made about causality, predictions of potential or calibrated transfer outcomes.

The release inventory confirmed all 25 known runtime artifacts, startup/source fingerprints, a complete 51,746-report catalogue, and no sensitive tracked-file candidates at the audited revision. Git history was not audited by that inventory. The developer confirmed functional testing and successful Windows clean-install testing on December 19, 2026; full final automated test evidence and independent verification were not supplied for this documentation pass. No new modelling or statistical analysis was run to create these documents.

## 8. Limitations and appropriate use

| Limitation | Consequence / mitigation |
|---|---|
| Historical coverage and team context | Performance reflects role, minutes, competition, team tactics and provider definitions; no current availability or league-strength adjustment. |
| Missing or sparse evidence | Preserve missingness, display sample caveats, require peer/attempt minima; no fabricated zero. |
| Recorded positions | Match role is not in-match tracking or a complete tactical role. |
| Age uncertainty | Use accepted evidence or conservative estimated bounds; avoid falsely precise ages. |
| Correlated features | May overweight a characteristic; choose a small, nonredundant metric set. |
| Clustering and similarity | Descriptive and role-specific, not ability or talent ranking. |
| Deterministic NLP | Language coverage is finite; review the complete interpreted query and edit manually. |
| Written reports | Statistical observations, not verified video observations; independent semantic/football evaluation incomplete. |
| Source availability and redistribution | The original data release is inaccessible; raw-input reproduction needs the retained snapshot. The declared data license and attribution are documented in `DATA_LICENSE.md`, but underlying third-party redistribution rights have not been independently verified. |

Use ScoutIQ to generate and investigate shortlists, compare context-matched evidence and formulate questions for human scouting. Do not use one score as an automatic recruitment decision.

## 9. Reproducibility and deployment

The notebook sequence documents data audit, cleaning, ETL, EDA, age enrichment, feature engineering, percentile rankings, exploratory statistical analysis, PCA, clustering, similarity and role-aware backend integration. Re-running the full research pipeline requires the original retained source snapshot; a fresh Git clone cannot replace it. Runtime loads fingerprint-verified existing artifacts, no refitting or notebook execution. The release builder allows only required runtime data; personal SQLite workspaces, raw data, archived AI checkpoints, credentials and development environments are excluded. Setup installs dependencies; normal runtime uses no PostgreSQL or Ollama. See `RELEASE_INSTALL.md` and the root README for current operational instructions. Older feature-specific docs may refer to superseded setup steps and branch names.

## Source map

- Notebooks 01–04, 16A–16B: source cleaning, identity and feature definitions.
- Notebook 17, 18A, 19B, 20; `nine_role_backend.md`, `pca_player_maps.md`: transformations, clustering, retrieval and caveats.
- `custom_recruitment_search.md`, `custom_recruitment_weights.md`, `advanced_player_comparison.md`: benchmark and ranking details.
- `natural_language_recruitment.md`, `scouting_intelligence_v21.md`, `written_scouting_reports.md`, `report_quality_evaluation.md`: language/report methods.
- Notebook 03, `docs/etl_pipeline.md`, `src/scoutiq_workspace.py`, `scripts/migrate_recruitment_workspace.py`: development database, reconciliation, local storage and optional migration.
- Root `README.md`, `DATA_LICENSE.md`, `RELEASE_INSTALL.md` and supplied local release inventory: current release policy and technical verification.

Attribution: OpenPlay (Noah Bair), https://github.com/nlbair/openplay. Declared data terms CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. ScoutIQ code is MIT-licensed; third-party rights remain separate. See root `DATA_LICENSE.md` for source attribution and applicable terms.
