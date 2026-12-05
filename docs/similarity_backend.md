# ScoutIQ similarity backend

Local research only pending source rights clarification. No database writes, training, external requests or artifact exports. Keep generated artifacts and executed player-level notebook outputs out of Git.

## Files and setup

- `src/scoutiq_similarity.py`: reusable search and explanation API.
- `tests/test_scoutiq_similarity.py`: standard-library unittest suite using synthetic profiles only.
- `notebooks/14_similarity_backend_integration.ipynb`: real-data regression against notebooks 12 and 13.

Extract the package into the existing repository root (beside `run_pipeline.py`). No existing files are replaced unless they already have the same new filename. Use the existing Python environment with pandas, numpy, parquet support and Jupyter. Run from the repository root:

```powershell
python -m unittest discover -s tests -p test_scoutiq_similarity.py -v
```

Run notebook 14 in the same environment. It verifies the fingerprints from notebooks 12 and 13 before loading the existing artifacts under `data/processed/scoutiq_ml/`. If a fingerprint fails, investigate the changed input; do not bypass verification. If upstream files were intentionally regenerated, rerun the corresponding pipeline notebooks and review the new baselines before relying on them. No additional data downloads are required.

## Application interface

```python
from pathlib import Path
from src.scoutiq_similarity import SimilarityEngine, SearchFilters

engine = SimilarityEngine.from_project(Path.cwd())
profiles = engine.profiles("name substring")
# UI selects one actual profile key from profiles, not a name alone.
row = profiles.iloc[0]  # only after checking that the result is nonempty
result = engine.search(row.comp, row.season, row.player_id,
    SearchFilters(season_min=2025, season_max=2025, min_minutes=900,
                  max_age=22, allow_uncertain=False, top_k=10))
```

`result.reference` holds the selected historical profile. `result.eligible_count` counts unique eligible candidates before truncation; `result.returned_count` is the returned count, and `result.fewer_than_requested` supports a UI warning. `result.recommendations` includes ranked distances, role and archetype metadata, warnings, two closest features and two largest gaps. `result.explanations` has the original per-feature standardized gaps and squared-distance contribution shares. `result.notice` describes limitations. `engine.profiles()` provides the local metadata table without standardized feature columns. `engine.roles` and `engine.features(role)` expose the registry. `engine.role_table(role)` returns a copy for local diagnostics. Do not expose all internal columns by default in a UI.

## Semantics

RMS is the equal-weight root mean square standardized difference. Smaller is closer; distances are not comparable across roles or interpretable as percentages. Clusters are metadata, not hard filters. Contribution shares are not causal importance, and sum to zero for exact matches. The closest/largest labels follow notebook 13. MAE is diagnostic only, not the production search metric.

Filter candidates by role, season start, minimum minutes, selected league codes and optional season-start age before retaining the latest eligible profile per player (highest minutes, then competition code for ties). Exclude the reference player across all seasons and leagues, and exclude known ended careers by default. Career status may be unknown. Age uses accepted age or valid estimated bounds; provisional dates are not used. Strict requires upper bound <= maximum; possible also permits lower bound <= maximum. Unknown or inconsistent bounds are excluded from age-filtered searches. The default search targets the 2025/26 observed season (season_start=2025), not the present date. Historical reference profiles can be compared with later candidate seasons; for as-of analysis explicitly set a ceiling. No silent relaxation or inferred availability. Manual football plausibility and source rights remain unresolved.

## Acceptance

The local regression should pass 14 synthetic tests, 21 reference searches, all notebook 12 feature explanations, 126 filters, 176 sensitivity comparisons, 63 exported closest/largest feature labels, and 1,369 chronological retrieval records. This verifies parity, not football validity. No full real-data regression was possible when preparing these files because the local Parquet index and notebook 12 outputs were not supplied.
