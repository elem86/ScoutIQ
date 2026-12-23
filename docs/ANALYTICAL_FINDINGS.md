# ScoutIQ — Analytical findings

**Scope:** v1.0 release candidate | December 2026

ScoutIQ supports historical, data-driven football recruitment and scouting. It combines descriptive statistics, role-specific unsupervised learning, nearest-neighbour retrieval, and evidence-linked reports. It is a decision-support tool, not a predictor of future player success.

## 1. Data feasibility and cleaning

The initial five-league audit documented 629,534 player-match records, 9,535 identifiable players, 21,563 matches and 12 seasons. The cleaned historical dataset contains:

| Measure | Count |
|---|---:|
| Validated player-match records | 628,578 |
| Unique retained players | 9,517 |
| Retained matches | 21,528 |
| Competition-season-player profiles | 32,560 |
| Profiles meeting the 900-minute rule | 20,025 |
| 900-minute profiles with identified primary position | 20,022 |
| Excluded records from selected scope | 956 |

Source: notebooks 01–02, particularly their recorded conclusions; `docs/etl_pipeline.md`. These figures describe the historical cleaning stage, not the count of current eligible candidates or the later multi-position catalogue. The release README describes the report research snapshot as covering 2018/19–2025/26 where available; the initial audit's wider 12-season scope should not be conflated with the report snapshot.

Key findings: scrape-time age metadata was not reliable historical age evidence; substitute labels did not reliably identify tactical roles; provider passing percentages required recalculation from event counts. Cleaning preserved the raw source and excluded documented problematic records, retained valid zero-minute appearances for season totals, and checked keys, playing time, aggregates and referential integrity.

## 2. Role-aware identity and coverage

The original season-profile grain was `(comp, season, player_id)`. Later analysis moved to `(comp, season, player_id, position_group_observed)` so a player's different recorded roles could coexist. Nine final groups are goalkeeper, centre-back, full-back, wide defensive role, defensive midfielder, central midfielder, attacking midfielder, winger and striker. Wide attacking/midfield roles are consolidated into Winger while defensive-wide roles remain separate.

The documented nine-role release design has 24,589 ML-ready records: 14,094 historical training, 2,628 standard holdout and 7,867 emerging profiles; 3,534 Winger records. These are expected release counts from `docs/nine_role_backend.md` and the Notebook 19A/19B design, not a fresh count from the local index in this documentation pass. The later written-report catalogue includes profiles beyond the ML-ready subset. Counts refer to records, not unique players.

The uploaded release inventory confirmed 51,746 completed deterministic v2.1 report records, all 25 required runtime data artifacts present, matching startup fingerprints and matching report source signature. The artifacts total 503,497,392 bytes (503.5 MB decimal). This confirms catalogue availability and technical integrity, not independent football correctness.

## 3. Winger retrieval sensitivity: documented quantitative result

Notebook 19B and Notebook 20 document 119 historical self-retrieval comparisons on the same Winger population.

| Retrieval variant | Top-10 self matches | Top-10 rate |
|---|---:|---:|
| 8-feature RMS | 16/119 | 13.45% |
| 8-feature MAE | 21/119 | 17.65% |
| 11-feature RMS | 21/119 | 17.65% |

The selected 11-feature RMS approach improved top-10 retrieval by 4.20 percentage points against 8-feature RMS (five extra self matches), tied 8-feature MAE on that measure and recorded median self-rank 71 versus 105 for 8-feature RMS. Mean reciprocal rank was 0.0997, documented as best among compared variants. The eight-feature Winger clustering/PCA projection was retained; only the retrieval representation changed. Other eight roles retained their prior retrieval vectors and models.

Interpretation: this is temporal repeatability of historical player profiles, on previously inspected holdout data. It is not evidence of transfer success, talent prediction, expert agreement, generalization to unseen players, or an untouched confirmatory test. Do not call 17.65% “model accuracy.”

## 4. AI narrative experiment and release decision

| Measure | Result |
|---|---:|
| Readable generated AI drafts | 10,775 |
| Failed generation attempts | 1 |
| Drafts triggering at least one heuristic screening flag | 9,197 (85.35%) |
| Drafts without flags | 1,578 (14.65%) |

Source: local report-quality aggregate previously shared during development; these counts are also recorded in the merged README. The archived screening tested language risk, missing evidence/caveats, direction consistency and repetition. Flags overlap and are not adjudicated factual errors. A selected 50-pair manual review design was prepared; independent semantic validation was not completed. Unflagged reports are not automatically approved.

Decision: ship one deterministic evidence-linked assessment interface, not AI drafts. The v2.1 catalogue preserves exact profile identity, minutes and evidence, links claims to metrics, and validates matching source signatures. An embedded runtime LLM was considered but declined to keep the application lightweight. The natural-language recruitment assistant remains rule-based and requires review of proposed criteria.

## 5. What we can and cannot claim

**Supported:** a documented data-cleaning process that can be repeated with the retained source snapshot; recorded-role segmentation; descriptive percentiles; historically evaluated, explainable similarity; a completed statistical report catalogue; functional local recruitment workflows; an audited runtime inventory. The developer confirmed functional testing and successful Windows clean-install testing on December 19, 2026; full final automated output and independent clean-install evidence have not been supplied for this documentation pass.

**Not established:** causal player development, future potential, predictive transfer accuracy, superiority over human scouts, league-strength adjustment, current transfer availability, independent validation of tactical labels or AI narrative factual-error rates. The cleared Notebook 08 contains an exploratory paired-development test design but no executed effect estimates, confidence intervals or p-values in the repository. Do not invent them or present planned hypotheses as findings.

## 6. Presentation takeaways

1. Reliable recruitment starts with reliable data and correct identity.
2. Recorded-position benchmarks are more relevant than a universal player rating.
3. ML feature selection should be justified by evidence, with explicit evaluation limits.
4. A transparent deterministic report can be preferable to unvalidated generated prose.
5. ScoutIQ translates analytics into a practical scouting workflow: describe, filter, compare, inspect, shortlist, plan and export.

## Source map

- `notebooks/01_data_audit.ipynb`, `notebooks/02_data_cleaning.ipynb`: recorded data audit and cleaning conclusions.
- `notebooks/08_statistical_analysis.ipynb`: exploratory study design; outputs cleared.
- `notebooks/19B_nine_role_similarity_validation.ipynb`, `notebooks/20_nine_role_backend_integration.ipynb`, `docs/nine_role_backend.md`: documented retrieval comparison and model decisions.
- `README.md`, `docs/report_quality_evaluation.md`, `docs/scouting_intelligence_v21.md`: report policy and quality-evaluation method.
- Local `dist/scoutiq_release_inventory.json` supplied during release preparation: aggregate runtime and catalogue verification; not a file to commit.

Data: OpenPlay (Noah Bair), dataset v0.1.0, declared CC BY 4.0 in upstream documentation. The release was obtained while available; as of December 23, 2026, the original published download is inaccessible. Research relies on the retained snapshot and the app on local derived artifacts. Underlying third-party redistribution rights have not been independently verified; see `DATA_LICENSE.md`. No player-level source data are included in this document.
