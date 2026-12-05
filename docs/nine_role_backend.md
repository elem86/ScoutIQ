# ScoutIQ — Nine-role similarity backend (Notebook 20)

## Scope and compatibility

This integration leaves `src/scoutiq_similarity.py` and the existing Streamlit MVP untouched. The new **`NineRoleSimilarityEngine`** in `src/scoutiq_nine_role_similarity.py` uses a strict four-part `(comp, season, player_id, position_group_observed)` key. Multiple same-season positional records for a player can coexist. It reuses the tested `SearchFilters`, RMS nearest-neighbour ranking, recruitment eligibility and squared-distance contribution functions from the original backend.

Nine position groups: Goalkeeper, Centre-back, Full-back, Wide defensive role, Defensive midfielder, Central midfielder, Attacking midfielder, Winger, Striker. Winger contains `ML/MR/AML/AMR/FWL/FWR`; the `DL/DR` and `DML/DMR` defensive-wide codes remain separate. The original source position codes and unknown substitute positions are not guessed or changed.

## Reviewed statistical decisions

- The **merged Winger 8-feature clustering model and assignments** from 19A are preserved, including warning cutoffs.
- **11 independently standardized Winger features** (`wide_union`) from 18C are used for equal-weight RMS **retrieval** only.
- The eight unaffected positions retain their exact prior standardized retrieval vectors and selected models.
- 19B exploratory historical retrieval (119 Winger comparisons): 8-feature RMS 16/119 top ten, 8-feature MAE 21/119, 11-feature RMS 21/119, with best median self-rank (71) and mean reciprocal rank (0.0997) for 11-feature RMS. This was used for development selection on previously inspected data, **not an untouched final test or proof of scouting validity**.
- Cluster 0 is *Lower attacking involvement* (1,138 training cases); Cluster 1 is *High creation and shooting involvement* (659). These are relative, provisional, descriptive names; `archetype_review_required=True` until independent footage review. High event counts do not equate to ability or potential.

## Expected validation results

| Measure | Expected |
|---|---:|
| Profile records | 24,589 |
| Role count | 9 |
| Winger records | 3,534 |
| Preserved non-Winger records | 21,055 |
| Historical training | 14,094 |
| Holdout | 2,628 |
| Emerging (450–899 positional minutes) | 7,867 |
| Feature registry entries | 71 (60 other-role + 11 Winger) |
| Reference searches | 9 |
| Search recommendations | 90 |
| Recommendation explanations | 710 (60 other-role combinations + 11 Winger; ten candidates per role) |

**Note:** the 710 expectation assumes the other eight roles have 60 total features; the saved 19A index originally had 68 entries (60 + 8). Notebooks 19A and 19B provided 680 explanation rows, reflecting 68 combinations over ten recommendations. The new total is therefore 710.

## Files

- New notebook: `notebooks/20_nine_role_backend_integration.ipynb`
- New module: `src/scoutiq_nine_role_similarity.py`
- New regression tests: `tests/test_scoutiq_nine_role_similarity.py`
- This document: `docs/nine_role_backend.md`
- Local-only generated artifacts: `data/processed/scoutiq_ml/nine_role_release_candidate/`

The builder verifies the source 19A/19B artifact manifests, preserves the old 19A nine-role index, joins the 18C Winger 11-feature vectors on all four key columns, checks raw minutes and data splits, regenerates nine read-only search examples, compares **all eight unaffected roles'** result order, distance and explanation values with 19A, and creates a separate fingerprinted local release-candidate index.

## Runbook

1. Extract the package at the root of your ScoutIQ checkout, preserving folder structure. Stay on `feature/multi-position-profiles`.
2. Do not overwrite any existing `scoutiq_similarity.py` or Streamlit files.
3. Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v` in your existing environment.
4. Open Notebook 20 from `notebooks/` and execute **Restart Kernel and Run All Cells**.
5. Send the final summary and any errors before committing; clear notebook outputs before Git commit.
6. Do not commit generated data, images, individual player details, Parquet, Joblib, audit CSVs or credentials; source licensing and permissions remain unresolved.

## Loading the new engine

```python
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine, SearchFilters
engine = NineRoleSimilarityEngine.from_project(ROOT)
profile = engine.reference('eng', '2526', some_player_id, 'Winger')
result = engine.search('eng', '2526', some_player_id, 'Winger',
    SearchFilters(season_min=2024, season_max=2025, min_minutes=900))
```

This four-key API is *not* compatible with the current three-key `profile_key` / `compare_profiles` helper in Streamlit v3. Streamlit v4 must update selectors, role-aware raw-stat mappings and comparisons deliberately. Avoid a silent automatic fallback to a different position.

For user-facing scouting interpretation, similarity distances are meaningful only within the same feature space and role, not an ability, potential, market price, tactical certainty, or proof of current availability. Historical ages and career-status labels have known uncertainty.
