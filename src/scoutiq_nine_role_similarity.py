"""Read-only nine-role ScoutIQ similarity engine and release-candidate builder.

Does not modify the legacy ScoutIQ similarity engine or Streamlit MVP.
All player-level data and model artifacts must remain local/private until licensing is cleared.

Clustering: retained 8-feature merged Winger model from Notebook 19A.
Retrieval: 11-feature independently scaled Winger union from Notebook 18C.
Eight other roles: unchanged training models, clusters and retrieval vectors.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd

from src.scoutiq_similarity import (
    SearchFilters, SearchResult, distances, filtered, rank_pool,
    explain_matches, verify_fingerprints, sha256,
)

KEY = ["comp", "season", "player_id"]
ROLE = "position_group_observed"
RKEY = KEY + [ROLE]
RELEASE_SUBDIR = "scoutiq_ml/nine_role_release_candidate"
SIM_SUBDIR = "scoutiq_ml/nine_role_similarity"
WIDE_SUBDIR = "scoutiq_ml/wide_position_consolidation_experiment"
VAL_SUBDIR = "scoutiq_ml/nine_role_validation"
ARCHETYPES = {
    0: ("Lower attacking involvement", "Lower recorded chance creation, dribbling and shooting involvement relative to the historical Winger training clusters; fewer dispossessions. Descriptive, not an ability rating."),
    1: ("High creation and shooting involvement", "Higher recorded chance creation, completed dribbles, non-penalty xG and goals relative to the historical Winger training clusters; more dispossessions. Descriptive, not an ability rating."),
}
RELEASE_FILES = (
    "nine_role_release_index.parquet",
    "nine_role_release_feature_registry.csv",
    "nine_role_release_summary.csv",
    "nine_role_release_query_audit.csv",
    "nine_role_release_example_recommendations.csv",
    "nine_role_release_explanations.csv",
    "nine_role_release_source_fingerprints.csv",
)
SOURCE_FILES = (
    f"{SIM_SUBDIR}/nine_role_similarity_index.parquet",
    f"{SIM_SUBDIR}/nine_role_similarity_feature_registry.csv",
    f"{SIM_SUBDIR}/nine_role_similarity_query_audit.csv",
    f"{SIM_SUBDIR}/nine_role_similarity_example_recommendations.csv",
    f"{SIM_SUBDIR}/nine_role_similarity_explanations.csv",
    f"{SIM_SUBDIR}/nine_role_artifact_fingerprints.csv",
    f"{WIDE_SUBDIR}/wing_experiment_matrix_wide_union.parquet",
    f"{VAL_SUBDIR}/validation_historical_summary.csv",
    f"{VAL_SUBDIR}/validation_winger_feature_comparison.csv",
    f"{VAL_SUBDIR}/validation_winger_cluster_review.csv",
    f"{VAL_SUBDIR}/validation_artifact_fingerprints.csv",
)


def _index_strings(frame):
    frame = frame.copy()
    for c in ("comp", "season"):
        frame[c] = frame[c].astype(str)
    return frame


def install_winger_union(index, registry, challenger):
    """Keep the old 8-feature *cluster assignments*, replace Winger retrieval z's.

    Index/registry/challenger are dataframes loaded from Notebook 19A and 18C.
    Caller remains responsible for hashing and release provenance.
    """
    idx, reg, wide = _index_strings(index), registry.copy(), _index_strings(challenger)
    if len(idx) != 24589 or idx.primary_position.nunique() != 9 or "Wide midfielder" in set(idx.primary_position):
        raise ValueError("Unexpected baseline nine-role index or taxonomy")
    if idx.duplicated(RKEY).any() or wide.duplicated(RKEY).any():
        raise ValueError("Duplicate four-part profile identity")
    if not idx[ROLE].eq(idx.primary_position).all():
        raise ValueError("Recorded-role and primary-position conflict")
    if set(wide[ROLE]) != {"Winger"} or len(wide) != 3534:
        raise ValueError("Unexpected Winger union population")
    zcols = sorted(c for c in wide if c.startswith("z__"))
    if len(zcols) != 11:
        raise ValueError(f"Winger union must contain 11 standardized features: {len(zcols)}")
    orig_winger = idx.loc[idx.primary_position.eq("Winger")]
    if len(orig_winger) != len(wide):
        raise ValueError("Winger population has changed")
    if set(map(tuple, orig_winger[RKEY].itertuples(index=False,name=None))) != set(map(tuple,wide[RKEY].itertuples(index=False,name=None))):
        raise ValueError("Winger role keys differ between feature sets")
    if wide[['minutes','season_start']].isna().any().any():
        raise ValueError("Missing wide-player metadata")
    alt_cols = {c: "union__" + c for c in zcols}
    for c in ('minutes','season_start','split'):
        alt_cols[c] = 'union__' + c
    ch = wide[RKEY + ['minutes','season_start','split'] + zcols].rename(columns=alt_cols)
    merged = idx.merge(ch, on=RKEY, how='left', validate='one_to_one', indicator=True)
    winger = merged.primary_position.eq('Winger')
    if not merged.loc[winger, '_merge'].eq('both').all() or not merged.loc[~winger, '_merge'].eq('left_only').all():
        raise ValueError('Challenger joined unexpected roles or omitted Winger records')
    for c in ('minutes','season_start','split'):
        if not merged.loc[winger,c].eq(merged.loc[winger,'union__'+c]).all():
            raise ValueError(f'Winger {c} differs between baseline and union')
    # Identities, cluster IDs, centroid warnings, and non-Winger vectors are unchanged.
    for c in zcols:
        new = 'union__' + c
        values = merged.loc[winger,new].to_numpy(dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError('Nonfinite Winger union feature '+c)
        if c not in merged:
            merged[c] = np.nan
        merged.loc[winger,c] = values
    temp = ['_merge'] + list(alt_cols.values())
    merged = merged.drop(columns=temp)
    old_other = idx.loc[~idx.primary_position.eq('Winger')].reset_index(drop=True)
    new_other = merged.loc[~merged.primary_position.eq('Winger'),idx.columns].reset_index(drop=True)
    pd.testing.assert_frame_equal(old_other,new_other,check_dtype=False)
    if not merged.loc[winger,'cluster_id'].isin(ARCHETYPES).all():
        raise ValueError('Unexpected Winger cluster assignment')
    merged.loc[winger,'archetype'] = merged.loc[winger,'cluster_id'].map(lambda x: ARCHETYPES[int(x)][0])
    merged.loc[winger,'archetype_description'] = merged.loc[winger,'cluster_id'].map(lambda x: ARCHETYPES[int(x)][1])
    # Labels are descriptive, but have not yet been assessed with independent film review.
    merged.loc[winger,'archetype_review_required'] = True
    merged['similarity_feature_set'] = np.where(winger,'wide_union_11_rms','unchanged_8_roles_rms')
    registry_other = reg.loc[~reg.primary_position.eq('Winger')].copy()
    old_wide_n = len(reg.loc[reg.primary_position.eq('Winger')])
    if old_wide_n != 8:
        raise ValueError('Unexpected prior Winger registry')
    replacement = pd.DataFrame({
        'primary_position':'Winger',
        'feature':[c.removeprefix('z__') for c in zcols],
        'matrix_column':zcols,
        'weight':1/len(zcols),
    })
    registry_out = pd.concat([registry_other, replacement],ignore_index=True)
    if len(registry_out)!=71 or registry_out.duplicated(['primary_position','matrix_column']).any():
        raise ValueError('Invalid final registry')
    if not registry_out.groupby('primary_position').weight.sum().sub(1).abs().lt(1e-10).all():
        raise ValueError('Final feature weights must sum to 1 per role')
    if not merged.split.value_counts().to_dict()=={'train':14094,'holdout':2628,'emerging':7867}:
        raise ValueError('Profile split population changed')
    if merged.duplicated(RKEY).any():
        raise ValueError('Final index not unique on four-part identity')
    for role,group in merged.groupby('primary_position'):
        cols = registry_out.loc[registry_out.primary_position.eq(role),'matrix_column'].tolist()
        if not np.isfinite(group[cols].to_numpy(dtype=np.float64)).all():
            raise ValueError(f'Nonfinite role vectors: {role}')
    return merged, registry_out


class NineRoleSimilarityEngine:
    """Separate read-only API to keep the original three-part-key engine intact."""

    def __init__(self,index,registry):
        self._index = _index_strings(index)
        self._registry = registry.copy()
        required = set(RKEY + ['primary_position','season_start','minutes','split',
            'recruitment_excluded','age_accepted','age_estimated_lower','age_estimated_upper',
            'player','profile_last_team','cluster_id','archetype','assignment_warning',
            'role_shift_warning','career_status','birth_date_status'])
        if required - set(self._index):
            raise ValueError(f'Missing index columns: {sorted(required-set(self._index))}')
        if (self._index.empty or self._index[RKEY].isna().any().any()
                or self._index.duplicated(RKEY).any()
                or not self._index[ROLE].eq(self._index.primary_position).all()):
            raise ValueError('Invalid or ambiguous four-part profile keys')
        if (not self._index.recruitment_excluded.isin([True,False]).all()
                or self._registry.duplicated(['primary_position','matrix_column']).any()
                or not {'primary_position','matrix_column','weight'}<=set(self._registry)):
            raise ValueError('Invalid registry or recruitment metadata')
        if set(self._index.primary_position) != set(self._registry.primary_position):
            raise ValueError('Registry and index roles differ')
        self._tables = {r:g.copy() for r,g in self._index.groupby('primary_position')}
        self._features = {}
        for role, group in self._registry.groupby('primary_position'):
            cols = group.matrix_column.tolist()
            if (not cols or not all(isinstance(c,str) and c.startswith('z__') for c in cols)
                    or not np.allclose(group.weight.to_numpy(dtype=float),1/len(cols))
                    or not set(cols)<=set(self._index)):
                raise ValueError(f'Invalid feature registry: {role}')
            if not np.isfinite(self._tables[role][cols].to_numpy(dtype=float)).all():
                raise ValueError(f'Nonfinite standardized values for {role}')
            self._features[role] = cols

    @classmethod
    def from_project(cls,root):
        data = Path(root) / 'data' / 'processed'
        rel = data / RELEASE_SUBDIR
        verify_fingerprints(rel,rel/'nine_role_release_artifact_fingerprints.csv',RELEASE_FILES)
        verify_fingerprints(data,rel/'nine_role_release_source_fingerprints.csv',SOURCE_FILES)
        return cls(pd.read_parquet(rel/'nine_role_release_index.parquet'),
                   pd.read_csv(rel/'nine_role_release_feature_registry.csv'))

    @property
    def profile_count(self):
        return len(self._index)

    @property
    def roles(self):
        return tuple(sorted(self._features))

    def features(self,role):
        return list(self._features[role])

    def role_table(self,role):
        return self._tables[role].copy()

    def profiles(self,name=None):
        df = self._index
        if name is not None:
            df = df.loc[df.player.astype('string').str.contains(str(name),case=False,regex=False,na=False)]
        return df.drop(columns=[c for c in df.columns if c.startswith('z__')]).copy()

    def reference(self,comp,season,player_id,role):
        if not isinstance(role,str) or not role.strip():
            raise KeyError('Recorded position is required')
        df = self._index
        rows = df.loc[df.comp.eq(str(comp)) & df.season.eq(str(season))
                      & df.player_id.astype(str).eq(str(player_id))
                      & df[ROLE].eq(role)]
        if len(rows) != 1:
            raise KeyError(f'Profile key not found: {comp}:{season}:{player_id}:{role}')
        return rows.iloc[0].copy()

    def search(self,comp,season,player_id,role,filters=None):
        cfg = SearchFilters() if filters is None else filters
        if not isinstance(cfg,SearchFilters):
            raise TypeError('filters must be SearchFilters')
        q = self.reference(comp,season,player_id,role)
        cols = self._features[q.primary_position]
        pool = filtered(q,self._tables[q.primary_position],
            season_min=cfg.season_min,season_max=cfg.season_max,
            min_minutes=cfg.min_minutes,max_age=cfg.max_age,
            allow_uncertain=cfg.allow_uncertain,leagues=cfg.leagues,
            exclude_ended=cfg.exclude_ended)
        hits = rank_pool(q,pool,cols,k=cfg.top_k)
        explanations = explain_matches(q,hits,cols)
        close,far = [],[]
        for _,p in hits.iterrows():
            differences = np.abs(p[cols].to_numpy(dtype=float)-q[cols].to_numpy(dtype=float))
            order = np.argsort(differences)
            close.append('; '.join(cols[i].removeprefix('z__') for i in order[:2]))
            far.append('; '.join(cols[i].removeprefix('z__') for i in order[-2:][::-1]))
        hits['closest_features'] = close
        hits['largest_gaps'] = far
        hits['reference_assignment_warning'] = q.assignment_warning
        return SearchResult(q,cfg,len(pool),hits,explanations)


def assert_saved_unaffected_rankings(old_results, new_results):
    """Strictly compare saved unaffected-role hits, normalizing only key dtypes.

    CSV inference (int64) and Parquet nullable integers (Int64) can contain the
    exact same IDs while DataFrame.equals() returns False. Never relax the
    candidate order, identity, exact role/season or distance checks.
    """
    keys = ['query_id', 'rank', 'player_id']
    extra = ['comp', 'season', ROLE]
    needed = set(keys + extra + ['distance'])
    for label, frame in [('saved Notebook 19A', old_results),
                         ('new Notebook 20', new_results)]:
        missing = needed - set(frame)
        if missing:
            raise ValueError(f'{label} missing saved recommendation columns: {sorted(missing)}')
        if frame[keys].isna().any().any():
            raise ValueError(f'{label} has missing recommendation identity')
        if frame.duplicated(['query_id', 'rank']).any():
            raise ValueError(f'{label} duplicates query/rank combinations')

    def canonical(frame):
        out = frame.copy()
        for col in ['query_id', 'comp', 'season', ROLE]:
            out[col] = out[col].astype(str)
        for col in ('rank', 'player_id'):
            numbers = pd.to_numeric(out[col], errors='raise')
            if not np.isfinite(numbers.astype(float)).all():
                raise ValueError(f'Non-finite {col} in recommendation key')
            integers = numbers.astype('int64')
            if not np.equal(numbers.to_numpy(dtype=float), integers.to_numpy(dtype=float)).all():
                raise ValueError(f'Non-integral {col} in recommendation key')
            out[col] = integers
        return out.sort_values(['query_id', 'rank'], kind='stable').reset_index(drop=True)

    old = canonical(old_results)
    new = canonical(new_results)
    compare_cols = keys + extra
    old_view = old[compare_cols]
    new_view = new[compare_cols]
    if len(old_view) != len(new_view) or not old_view.equals(new_view):
        comparison = old_view.add_suffix('_saved').join(new_view.add_suffix('_new'), how='outer')
        # Show actual mismatched query/rank/player IDs instead of an opaque error.
        changed = pd.Series(False, index=comparison.index)
        for col in compare_cols:
            a = comparison[col + '_saved']
            b = comparison[col + '_new']
            changed |= ~(a.eq(b) | (a.isna() & b.isna()))
        examples = comparison.loc[changed].head(8).to_dict('records')
        raise ValueError(
            f'Unaffected-role recommendation IDs/order genuinely changed: '
            f'{int(changed.sum())} differing rows; first differences: {examples}'
        )
    np.testing.assert_allclose(old.distance.to_numpy(dtype=float),
                               new.distance.to_numpy(dtype=float),
                               atol=1e-10, rtol=1e-10,
                               err_msg='Unaffected-role distances changed')
    return len(old)


def build_release_candidate(root, *, export=True):
    """Construct the selected 11-feature retrieval release without changing 19A.

    Returns a dict of frames. Setting export=False supports inspect-only operation.
    """
    data = Path(root)/'data'/'processed'
    sim = data/SIM_SUBDIR
    wide_path = data/WIDE_SUBDIR
    val = data/VAL_SUBDIR
    verify_fingerprints(sim,sim/'nine_role_artifact_fingerprints.csv')
    verify_fingerprints(val,val/'validation_artifact_fingerprints.csv')
    idx = pd.read_parquet(sim/'nine_role_similarity_index.parquet')
    reg = pd.read_csv(sim/'nine_role_similarity_feature_registry.csv')
    wide = pd.read_parquet(wide_path/'wing_experiment_matrix_wide_union.parquet')
    final,registry = install_winger_union(idx,reg,wide)
    engine = NineRoleSimilarityEngine(final,registry)
    old_queries = pd.read_csv(sim/'nine_role_similarity_query_audit.csv')
    old_results = pd.read_csv(sim/'nine_role_similarity_example_recommendations.csv')
    old_explanations = pd.read_csv(sim/'nine_role_similarity_explanations.csv')
    wing_validation = pd.read_csv(val/'validation_historical_summary.csv')
    winger_query_cases = pd.read_csv(val/'validation_winger_feature_comparison.csv')
    w = wing_validation.loc[wing_validation.primary_position.eq('Winger')]
    if set(w.variant) != {'mae_baseline','rms_baseline','rms_wide_union'}:
        raise ValueError('Missing prior Winger alternative evaluation')
    # These are reviewed exploratory results, not a held-out final model test.
    expected = {'rms_baseline':(119,0.13445378151260504),
                'rms_wide_union':(119,0.17647058823529413)}
    for variant,(n,top10) in expected.items():
        row=w.loc[w.variant.eq(variant)].iloc[0]
        if int(row.n)!=n or not np.isclose(float(row.top10_rate),top10,atol=1e-12):
            raise ValueError('Historical selection evidence changed')
    cfg = SearchFilters(season_min=2024,season_max=2025,min_minutes=900,top_k=10)
    if len(winger_query_cases)!=5:
        raise ValueError('Expected five Winger side-by-side queries from Notebook 19B')
    for case in winger_query_cases.itertuples(index=False):
        c,s,p,r=case.reference_id.split(':',3)
        if r!='Winger':
            raise ValueError('Unexpected role in Winger challenger cases')
        hits=engine.search(c,s,int(p),r,cfg).recommendations
        expected=[int(x) for x in case.union_top10_player_ids.split(';')]
        if hits.player_id.astype(int).tolist()!=expected:
            raise ValueError(f'11-feature challenger ranking differs from 19B for {case.reference_id}')
    query_rows,hit_frames,explanation_frames=[],[],[]
    for rec in old_queries.itertuples(index=False):
        # query_id is comp:season:player_id:position, position can contain spaces.
        comp,season,pid,role = rec.query_id.split(':',3)
        result = engine.search(comp,season,int(pid),role,cfg)
        hits=result.recommendations
        if len(hits)!=10:
            raise ValueError('Unexpected saved query result count')
        query_rows.append(dict(query_id=rec.query_id,primary_position=role,
            eligible_count=result.eligible_count,returned=len(hits),features=len(engine.features(role)),
            max_distance=float(hits.distance.max())))
        hit_frames.append(hits[['comp','season','player_id',ROLE,'player','profile_last_team',
            'cluster_id','archetype','assignment_warning','role_shift_warning',
            'minutes','rank','distance','same_archetype']].assign(query_id=rec.query_id))
        explanation_frames.append(result.explanations.assign(query_id=rec.query_id,primary_position=role))
    q = pd.DataFrame(query_rows)
    recs = pd.concat(hit_frames,ignore_index=True)
    expl = pd.concat(explanation_frames,ignore_index=True)
    # All eight unaffected roles must reproduce original 19A top-ten player IDs, order,
    # distances and feature explanations; Winger is intentionally re-ranked.
    old_normal = old_results.loc[~old_results[ROLE].eq('Winger')]
    new_normal = recs.loc[~recs[ROLE].eq('Winger')]
    unaffected_hits_checked = assert_saved_unaffected_rankings(old_normal, new_normal)
    e1 = old_explanations.loc[~old_explanations.primary_position.eq('Winger')]
    e2 = expl.loc[~expl.primary_position.eq('Winger')]
    pair_cols = ['query_id','rank','candidate_player_id','feature']
    both = e1.merge(e2,on=pair_cols,how='outer',indicator=True,validate='one_to_one',suffixes=('_old','_new'))
    if not both._merge.eq('both').all():
        raise ValueError('Unaffected-role explanation keys changed')
    for col in ['reference_z','candidate_z','distance_contribution']:
        np.testing.assert_allclose(both[col+'_old'],both[col+'_new'],atol=1e-10,rtol=1e-10)
    summary = pd.DataFrame([dict(
        profile_count=len(final),role_count=len(engine.roles),winger_profiles=int(final.primary_position.eq('Winger').sum()),
        training_profiles=int(final.split.eq('train').sum()),holdout_profiles=int(final.split.eq('holdout').sum()),
        emerging_profiles=int(final.split.eq('emerging').sum()),role_feature_combinations=len(registry),
        winger_clustering_features=8,winger_similarity_features=11,
        untouched_role_profiles=int((final.primary_position!='Winger').sum()),
        example_queries=len(q),example_hits=len(recs),explanation_rows=len(expl),
        winger_challenger_query_parity=len(winger_query_cases),
        unaffected_recommendation_rows_verified=unaffected_hits_checked,
        source_choice='exploratory_19B_historical',taxonomy='nine_role_v1',
    )])
    source_fps = pd.DataFrame([{'file':p,'sha256':sha256(data/p)} for p in SOURCE_FILES])
    outputs = {
        'nine_role_release_index.parquet':final,
        'nine_role_release_feature_registry.csv':registry,
        'nine_role_release_summary.csv':summary,
        'nine_role_release_query_audit.csv':q,
        'nine_role_release_example_recommendations.csv':recs,
        'nine_role_release_explanations.csv':expl,
        'nine_role_release_source_fingerprints.csv':source_fps,
    }
    if export:
        folder = data/RELEASE_SUBDIR
        folder.mkdir(parents=True,exist_ok=True)
        for name,frame in outputs.items():
            p=folder/name
            if name.endswith('.parquet'):
                frame.to_parquet(p,index=False)
            else:
                frame.to_csv(p,index=False)
        manifest = pd.DataFrame([{'file':name,'sha256':sha256(folder/name)} for name in RELEASE_FILES])
        manifest.to_csv(folder/'nine_role_release_artifact_fingerprints.csv',index=False)
        verify_fingerprints(folder,folder/'nine_role_release_artifact_fingerprints.csv',RELEASE_FILES)
        verify_fingerprints(data,folder/'nine_role_release_source_fingerprints.csv',SOURCE_FILES)
    return outputs
