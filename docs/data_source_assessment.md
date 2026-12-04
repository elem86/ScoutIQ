# ScoutIQ — Data Source Assessment

**Assessment date:** December 4, 2026

## Primary candidate: Openplay v0.1.0

Repository: https://github.com/nlbair/openplay

Openplay provides detailed player-match statistics and historical football event data covering Europe's five major domestic leagues.

The dataset has demonstrated strong technical suitability for player profiling, statistical analysis, clustering and similarity recommendations.

### Identified limitations

- Historical player age inconsistencies.
- Missing tactical positions for substitutes.
- Unidentified player records.
- Duplicate records and documented match-level inconsistencies.
- Potential errors in precomputed percentage metrics.

### Licensing assessment

The repository maintainer permits sharing and adapting the dataset with attribution. However, authorization from the original data provider has not been independently established.

Public redistribution and application deployment using Openplay data remain subject to further clarification.

### Attribution

Openplay (Noah Bair), https://github.com/nlbair/openplay

## Fallback dataset: Wyscout Research Dataset

Dataset: https://doi.org/10.6084/m9.figshare.c.4415000.v5

License: Creative Commons Attribution 4.0 International.

Reference: Pappalardo et al. (2019). A public data set of spatio-temporal match events in soccer competitions. Scientific Data, 6, 236.

## Decision

Openplay remains the preferred technical candidate, pending satisfactory clarification of upstream data usage rights.

If clarification cannot be obtained by December 5, 2026, Wyscout is the recommended alternative for the publicly deployed MVP.

ScoutIQ will use a single primary provider for performance statistics to maintain consistent metric definitions.