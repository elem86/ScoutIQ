"""Read-only ScoutIQ similarity backend, extracted from notebooks 12 and 13.

RMS of standardized feature gaps measures statistical similarity, not quality,
potential, current availability, or a probability. Compare distances within roles only.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
from numbers import Integral, Real

import numpy as np
import pandas as pd

KEY = ['comp', 'season', 'player_id']
LATEST_SEASON = 2025
TOP_K = 10
NOTICE = ('Local research only. Age refers to the season start, not today. '
          'Current availability is unverified. Distances are role-specific; '
          'statistical similarity is not ability or potential.')
EXPLANATION_COLUMNS = ['candidate_player_id', 'rank', 'feature', 'reference_z',
                       'candidate_z', 'absolute_z_gap', 'distance_contribution']


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_fingerprints(data_dir, manifest, expected_files=None):
    """Fail closed on missing or stale files. Paths are relative to data/processed."""
    data_dir = Path(data_dir).resolve()
    source = pd.read_csv(manifest, dtype=str)
    if (not {'file', 'sha256'} <= set(source) or source.empty
            or source[['file', 'sha256']].isna().any().any()):
        raise ValueError(f'Invalid manifest: {manifest}')
    names = source.file.str.replace('\\', '/', regex=False)
    if names.duplicated().any():
        raise ValueError(f'Duplicate manifest paths: {manifest}')
    if expected_files is not None and set(names) != set(expected_files):
        raise ValueError(f'Unexpected manifest entries: {manifest}')
    for name, digest in zip(names, source.sha256):
        path = (data_dir / name).resolve()
        if not path.is_relative_to(data_dir):
            raise ValueError(f'Unsafe manifest path: {name}')
        if sha256(path) != digest:
            raise ValueError(f'Stale input: {path}')
    return len(source)


def latest(pool):
    return (pool.sort_values(['season_start', 'minutes', 'comp', 'player_id'],
                             ascending=[False, False, True, True], kind='stable')
                .drop_duplicates('player_id').copy())


def distances(q, pool, cols, method='rms'):
    """MAE is available only as an exploratory diagnostic; RMS is the default."""
    if not cols:
        raise ValueError('At least one feature is required')
    a = pool[cols].to_numpy(dtype=float)
    b = q[cols].to_numpy(dtype=float)
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError('Non-finite standardized features')
    diff = a - b
    if method == 'rms':
        return np.sqrt(np.mean(diff**2, axis=1))
    if method == 'mae':
        return np.mean(np.abs(diff), axis=1)
    raise ValueError(f'Unknown distance method: {method}')


@dataclass(frozen=True)
class SearchFilters:
    season_min: int = LATEST_SEASON
    season_max: int = LATEST_SEASON
    min_minutes: int = 900
    max_age: float | None = None
    allow_uncertain: bool = False
    leagues: tuple[str, ...] | None = None
    exclude_ended: bool = True
    top_k: int = TOP_K

    def __post_init__(self):
        for name in ('season_min', 'season_max', 'min_minutes', 'top_k'):
            value = getattr(self, name)
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
                raise ValueError(f'{name} must be an integer')
        if self.season_min > self.season_max or self.min_minutes < 450 or self.top_k < 1:
            raise ValueError('Invalid season range, minutes (<450), or top_k (<1)')
        if self.max_age is not None and (isinstance(self.max_age, (bool, np.bool_))
                or not isinstance(self.max_age, Real) or not np.isfinite(self.max_age)
                or self.max_age < 0):
            raise ValueError('max_age must be a finite nonnegative number or None')
        for name in ('allow_uncertain', 'exclude_ended'):
            if not isinstance(getattr(self, name), (bool, np.bool_)):
                raise ValueError(f'{name} must be boolean')
        if self.leagues is not None:
            if isinstance(self.leagues, str):
                raise ValueError('Pass league codes as a collection, not a string')
            leagues = tuple(self.leagues)
            if any(not isinstance(x, str) or not x for x in leagues):
                raise ValueError('League codes must be nonempty strings')
            object.__setattr__(self, 'leagues', leagues)


def filtered(q, table, *, season_min=LATEST_SEASON, season_max=LATEST_SEASON,
             min_minutes=900, max_age=None, allow_uncertain=False, leagues=None,
             exclude_ended=True):
    cfg = SearchFilters(season_min, season_max, min_minutes, max_age,
                        allow_uncertain, leagues, exclude_ended)
    p = table.loc[table.primary_position.eq(q.primary_position)
                  & table.season_start.between(cfg.season_min, cfg.season_max)
                  & table.minutes.ge(cfg.min_minutes)
                  & table.player_id.ne(q.player_id)].copy()
    if cfg.leagues is not None:
        p = p.loc[p.comp.isin(cfg.leagues)].copy()
    if cfg.exclude_ended:
        p = p.loc[~p.recruitment_excluded.astype(bool)].copy()
    if cfg.max_age is not None:
        exact = pd.to_numeric(p.age_accepted, errors='coerce')
        lo = exact.fillna(pd.to_numeric(p.age_estimated_lower, errors='coerce'))
        hi = exact.fillna(pd.to_numeric(p.age_estimated_upper, errors='coerce'))
        valid = lo.notna() & hi.notna() & lo.le(hi)
        p = p.loc[valid & (hi.le(cfg.max_age) | (cfg.allow_uncertain & lo.le(cfg.max_age)))].copy()
    return latest(p)


def rank_pool(q, pool, cols, method='rms', k=TOP_K):
    if isinstance(k, (bool, np.bool_)) or not isinstance(k, Integral) or k < 1:
        raise ValueError('k must be a positive integer')
    p = pool.copy()
    p['distance'] = distances(q, p, cols, method)
    p = p.sort_values(['distance', 'player_id', 'comp'], kind='stable').head(k).copy()
    p['rank'] = np.arange(1, len(p) + 1)
    p['same_archetype'] = p.cluster_id.eq(q.cluster_id)
    return p


def explain_matches(q, results, cols):
    """RMS contributions: share of squared distance, zero for an exact match."""
    rows = []
    for _, c in results.iterrows():
        diff = c[cols].to_numpy(dtype=float) - q[cols].to_numpy(dtype=float)
        squared = diff**2
        total = squared.sum()
        for j, col in enumerate(cols):
            rows.append(dict(candidate_player_id=c.player_id, rank=c['rank'],
                             feature=col.removeprefix('z__'), reference_z=float(q[col]),
                             candidate_z=float(c[col]), absolute_z_gap=abs(diff[j]),
                             distance_contribution=squared[j]/total if total > 0 else 0.))
    return pd.DataFrame(rows, columns=EXPLANATION_COLUMNS)


def self_rank(ds, i, k=10):
    d = ds[i]
    tied = np.isclose(ds, d, rtol=1e-10, atol=1e-12)
    less = int(((ds < d) & ~tied).sum())
    equal = int(tied.sum())
    return 1 + less + (equal - 1)/2, less + equal <= k


def overlap(a, b):
    a, b = set(a), set(b)
    return len(a & b)/len(a | b) if a | b else np.nan


@dataclass
class SearchResult:
    reference: pd.Series
    filters: SearchFilters
    eligible_count: int
    recommendations: pd.DataFrame
    explanations: pd.DataFrame
    notice: str = NOTICE

    @property
    def returned_count(self):
        return len(self.recommendations)

    @property
    def fewer_than_requested(self):
        return self.eligible_count < self.filters.top_k


class SimilarityEngine:
    """Load the persisted index once, then reuse for multiple read-only searches."""
    def __init__(self, index, registry):
        self._index = index.copy()
        self._registry = registry.copy()
        required = set(KEY + ['primary_position', 'season_start', 'minutes', 'split',
            'recruitment_excluded', 'age_accepted', 'age_estimated_lower', 'age_estimated_upper',
            'player', 'profile_last_team', 'cluster_id', 'archetype', 'assignment_warning',
            'role_shift_warning', 'career_status', 'birth_date_status'])
        if not required <= set(self._index):
            raise ValueError(f'Missing index fields: {sorted(required - set(self._index))}')
        if not {'primary_position', 'matrix_column', 'weight'} <= set(self._registry):
            raise ValueError('Missing feature registry fields')
        self._index['season'] = self._index.season.astype(str)
        if (self._index.empty or self._index[KEY].isna().any().any()
                or self._index.duplicated(KEY).any()):
            raise ValueError('Invalid or duplicate profile keys')
        if (self._index.primary_position.isna().any()
                or not self._index.recruitment_excluded.isin([True, False]).all()):
            raise ValueError('Invalid positional or exclusion metadata')
        if (self._registry[['primary_position', 'matrix_column', 'weight']].isna().any().any()
                or self._registry.duplicated(['primary_position', 'matrix_column']).any()
                or set(self._index.primary_position) != set(self._registry.primary_position)):
            raise ValueError('Invalid role feature registry')
        self._features = {}
        self._tables = {r: g.copy() for r, g in self._index.groupby('primary_position')}
        for role, group in self._registry.groupby('primary_position', sort=False):
            cols = group.matrix_column.tolist()
            if (not all(isinstance(c, str) and c.startswith('z__') for c in cols)
                    or not np.allclose(group.weight.to_numpy(dtype=float), 1/len(cols))
                    or not set(cols) <= set(self._index)):
                raise ValueError(f'Invalid equal-weight feature space: {role}')
            if not np.isfinite(self._tables[role][cols].to_numpy(dtype=float)).all():
                raise ValueError(f'Non-finite features: {role}')
            self._features[role] = cols

    @classmethod
    def from_project(cls, root):
        """Verify notebook 12 sources and notebook 13 validated artifact hashes."""
        data = Path(root) / 'data' / 'processed'
        sim = data / 'scoutiq_ml' / 'similarity'
        val = data / 'scoutiq_ml' / 'validation'
        validated = ['player_similarity_index.parquet', 'similarity_feature_registry.csv',
                     'similarity_repeat_profile_audit.csv', 'similarity_query_audit.csv',
                     'similarity_example_recommendations.csv', 'similarity_source_fingerprints.csv']
        verify_fingerprints(data, val / 'validation_source_fingerprints.csv',
                            [f'scoutiq_ml/similarity/{x}' for x in validated])
        registry = pd.read_csv(sim / 'similarity_feature_registry.csv')
        roles = registry.primary_position.unique()
        expected = ['scoutiq_ml/archetypes/player_archetype_assignments.parquet',
                    'scoutiq_ml/archetypes/archetype_source_fingerprints.csv',
                    'scoutiq_features/player_season_features.parquet']
        expected += [f"scoutiq_ml/matrix_{r.lower().replace('-', '_').replace(' ', '_')}.parquet"
                     for r in roles]
        verify_fingerprints(data, sim / 'similarity_source_fingerprints.csv', expected)
        return cls(pd.read_parquet(sim / 'player_similarity_index.parquet'), registry)

    @property
    def profile_count(self):
        return len(self._index)

    @property
    def roles(self):
        return tuple(sorted(self._features))

    def features(self, role):
        return self._features[role].copy()

    def profiles(self, name=None):
        """Literal case-insensitive substring search; full key needed to select a profile."""
        p = self._index
        if name is not None:
            p = p.loc[p.player.astype('string').str.contains(str(name), case=False, regex=False, na=False)]
        return p.drop(columns=[c for c in p if c.startswith('z__')]).copy()

    def role_table(self, role):
        """Copy for local validation diagnostics, not a public data export."""
        return self._tables[role].copy()

    def reference(self, comp, season, player_id):
        p = self._index
        match = p.loc[p.comp.eq(comp) & p.season.eq(str(season))
                      & p.player_id.astype(str).eq(str(player_id))]
        if len(match) != 1:
            raise KeyError(f'Profile key not found or ambiguous: {comp}:{season}:{player_id}')
        return match.iloc[0].copy()

    def search(self, comp, season, player_id, filters=None):
        cfg = SearchFilters() if filters is None else filters
        if not isinstance(cfg, SearchFilters):
            raise TypeError('filters must be a SearchFilters instance')
        q = self.reference(comp, season, player_id)
        role = q.primary_position
        cols = self._features[role]
        pool = filtered(q, self._tables[role], season_min=cfg.season_min,
                        season_max=cfg.season_max, min_minutes=cfg.min_minutes,
                        max_age=cfg.max_age, allow_uncertain=cfg.allow_uncertain,
                        leagues=cfg.leagues, exclude_ended=cfg.exclude_ended)
        hits = rank_pool(q, pool, cols, k=cfg.top_k)
        explanations = explain_matches(q, hits, cols)
        closest, largest = [], []
        for _, c in hits.iterrows():
            gaps = np.abs(c[cols].to_numpy(dtype=float) - q[cols].to_numpy(dtype=float))
            order = np.argsort(gaps)  # same ordering as notebook 13
            closest.append('; '.join(cols[j].removeprefix('z__') for j in order[:2]))
            largest.append('; '.join(cols[j].removeprefix('z__') for j in order[-2:][::-1]))
        hits['closest_features'] = closest
        hits['largest_gaps'] = largest
        hits['reference_assignment_warning'] = q.assignment_warning
        return SearchResult(q, cfg, len(pool), hits, explanations)
