# ScoutIQ — PCA player maps

## Install on `feature/pca-player-maps`

Extract the archive into the repository root. Run:

```bash
python install_pca_player_maps.py
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

The guarded, idempotent installer adds an import, sidebar navigation item, and handler. It does not replace the existing application or modify the comparison and visual analysis pages. No new dependencies, data regeneration, fitting, database migrations, or notebook reruns are required if the verified Notebook 20 release artifacts are intact.

## Methodology

The map reads `pc_01`, `pc_02`, and any other populated `pc_XX` columns from `NineRoleSimilarityEngine.role_table`. Only complete-case profiles already present in the verified release index are mapped. Each point is a four-part competition-season-player-position record, not a unique player. Different roles have independently fitted PCA spaces; their axes and distances are not directly comparable. The Winger map deliberately uses the original merged Winger eight-feature projection retained from 19A, not the later 11-feature RMS retrieval vectors. Cluster assignments are retained; they are not recalculated on selected axes or filter changes.

The optional diagnostics read the original 19A index and registry verified against Notebook 20 source fingerprints. They require exact role identities, saved scores, minutes, splits, and cluster assignments to match the release. For centered historical training z matrix X and PC scores t, the original component coefficient vector can be recovered algebraically as Xᵀt / (tᵀt). The explained variance share is tᵀt / sum(X²). The code verifies standardization, orthonormality and score reconstruction before displaying these coefficients. This is not a fitted PCA. If original artifacts cannot be validated, the map still works without these optional diagnostics. Training cluster feature averages are descriptive and need not equal fitted K-means centroids, particularly if clustering was fitted in a different representation.

The map uses season, competition, cluster, data split, minutes, age and career-status filters, plus exact-profile search, highlighting, profile and watchlist navigation, group distribution and local PNG export. Each axis is independently selectable; equal axis scales preserve displayed geometry. Missing values are omitted rather than replaced with zero. The age cap includes uncertain estimates only when the complete interval qualifies. Filtered map counts do not change the fitted model or variance estimates. PCA proximity is not full-space RMS similarity, archetype membership is not ability, and axis signs are arbitrary.

## Acceptance checks

1. Open PCA player maps; check all nine positions and Winger's eight-feature caveat.
2. Select PC1/PC2 and alternate component pairs; confirm the chart and variance labels match.
3. Change season, league, archetype, training/holdout/emerging and minimum minutes. For emerging profiles, set minimum to 450. Empty filters should show no profiles.
4. Search for a player; highlight exact historical profiles; open an exact profile and save one to a local watchlist.
5. Check distribution totals against plotted profile counts, and the training variance/weights and group feature means. If diagnostics cannot be verified, investigate without accepting fabricated numbers.
6. Verify original Visual analysis, Player comparison (both modes), and Watchlists remain functional.
7. Confirm git contains only the source, installer, tests, documentation and application integration. Do not commit generated data, local images, exports, credentials or model files.

14 synthetic tests passed in the package authoring environment. Run the full existing suite and local browser acceptance against the actual release and database. Public deployment and external scouting validity remain unresolved.

## Usability update

For an already installed PCA page, overwrite the two PCA modules, existing PCA test file and this document. Do not rerun the installer. Selectors and chart axes show the two strongest absolute component coefficients using ScoutIQ's readable feature names, with PC number and original variance share. The selected-axis guide shows up to three largest positive and negative coefficients. These are statistical descriptions, not hand-assigned tactical roles or ability ratings. Labels derive exclusively from verified original diagnostics and remain independent of filters. Missing diagnostics explicitly fall back to the technical PC identifier; no labels are invented. No changes to coordinates, clustering, similarity, or source files. Three extra synthetic tests cover labels, missing diagnostics and chart axes.
