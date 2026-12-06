"""Optional weighted RMS retrieval on the unchanged, verified nine-role index."""
from collections.abc import Mapping
from numbers import Real
import numpy as np
import pandas as pd
from src.scoutiq_similarity import SearchFilters, SearchResult, filtered, EXPLANATION_COLUMNS


def normalized_weights(columns, weights):
    """Require an explicit, complete role feature map; zero ignores a feature."""
    if not columns or not isinstance(weights, Mapping) or set(weights) != set(columns):
        raise ValueError('Weights must specify every feature in the selected role exactly once.')
    vals = [weights[c] for c in columns]
    if any(isinstance(x, (bool, np.bool_)) or not isinstance(x, Real) or not np.isfinite(x) or x < 0 for x in vals):
        raise ValueError('Weights must be finite nonnegative numbers.')
    w = np.asarray(vals, dtype=float)
    if not w.max() > 0:
        raise ValueError('At least one feature must have positive importance.')
    w = w / w.max()  # avoids overflow when normalizing large finite inputs
    return w / w.sum()


def weighted_search(engine, comp, season, player_id, role, filters=None, *, weights):
    """Rank the entire eligible unique-player pool, not merely default top-k.

    Reuses existing filtering and tie order. Equal weights explicitly delegate to
    the original engine for bit-for-bit rank and distance parity. No model mutation.
    """
    cfg = SearchFilters() if filters is None else filters
    if not isinstance(cfg, SearchFilters):
        raise TypeError('filters must be SearchFilters')
    q = engine.reference(comp, season, player_id, role)
    cols = engine.features(q.primary_position)
    w = normalized_weights(cols, weights)
    if np.all(w == w[0]):
        result = engine.search(comp, season, player_id, role, cfg)
        e = result.explanations.copy()
        e['normalized_weight'] = e.feature.map(dict(zip([c.removeprefix('z__') for c in cols], w))).astype(float)
        e['weighted_squared_gap'] = e.normalized_weight * e.absolute_z_gap**2
        return SearchResult(result.reference, result.filters, result.eligible_count, result.recommendations, e)
    pool = filtered(q, engine.role_table(q.primary_position),
                    season_min=cfg.season_min, season_max=cfg.season_max,
                    min_minutes=cfg.min_minutes, max_age=cfg.max_age,
                    allow_uncertain=cfg.allow_uncertain, leagues=cfg.leagues,
                    exclude_ended=cfg.exclude_ended)
    a = pool[cols].to_numpy(dtype=float)
    b = q[cols].to_numpy(dtype=float)
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError('Non-finite standardized features')
    active = w > 0
    gaps = a[:, active] - b[active]
    pool['distance'] = np.sqrt(np.sum(gaps**2 * w[active], axis=1))
    hits = pool.sort_values(['distance', 'player_id', 'comp'], kind='stable').head(cfg.top_k).copy()
    hits['rank'] = np.arange(1, len(hits)+1)
    hits['same_archetype'] = hits.cluster_id.eq(q.cluster_id)
    rows, close, far = [], [], []
    active_indices = np.flatnonzero(active)
    for _, p in hits.iterrows():
        diff = p[cols].to_numpy(dtype=float) - b
        sq = np.zeros(len(cols))
        sq[active] = w[active] * diff[active]**2
        total = sq.sum()
        # Closest raw gaps among active features; largest drivers of weighted distance.
        corder = active_indices[np.argsort(np.abs(diff[active]), kind='stable')]
        forder = active_indices[np.argsort(-sq[active], kind='stable')]
        close.append('; '.join(cols[i].removeprefix('z__') for i in corder[:2]))
        far.append('; '.join(cols[i].removeprefix('z__') for i in forder[:2]))
        for j, col in enumerate(cols):
            rows.append(dict(candidate_player_id=p.player_id, rank=p['rank'],
                             feature=col.removeprefix('z__'), reference_z=float(q[col]),
                             candidate_z=float(p[col]), absolute_z_gap=abs(diff[j]),
                             distance_contribution=sq[j]/total if total > 0 else 0.,
                             normalized_weight=w[j], weighted_squared_gap=sq[j]))
    hits['closest_features'] = close
    hits['largest_gaps'] = far
    hits['reference_assignment_warning'] = q.assignment_warning
    e = pd.DataFrame(rows, columns=EXPLANATION_COLUMNS + ['normalized_weight','weighted_squared_gap'])
    return SearchResult(q,cfg,len(pool),hits,e)
