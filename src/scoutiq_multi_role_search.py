"""Cross-position descriptive recruitment. Existing signed evidence remains unchanged."""
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import ROLE, RKEY
from src.scoutiq_criteria_search import METRICS, scope_raw, numeric, metric_values, midrank
from src.scoutiq_recruitment_weights import score_preferences


def _cohorts(raw, roles, season):
    roles=tuple(roles)
    if len(roles)<2 or len(set(roles))!=len(roles):
        raise ValueError('Select at least two distinct recorded positions')
    groups={r:scope_raw(raw,r,season) for r in roles}
    if any(g.empty for g in groups.values()):
        raise ValueError('Each selected position must have recorded profiles in this season')
    return groups


def common_metrics(raw, roles, season):
    groups=_cohorts(raw,roles,season)
    # All roles must have at least some finite evidence for a shared metric.
    return [m for m,(category,_) in METRICS.items()
            if category!='goalkeeping' and all(metric_values(g,m).notna().any() for g in groups.values())]


def search_multi_role(raw, profiles, *, roles, season, metric, direction='highest', criteria=(), preferences=(),
                      leagues=None, min_minutes=900, max_age=None, exclude_ended=True, distinct_players=True,
                      top_k=20, rank_by_fit=False, benchmark='pooled', benchmark_minutes=900, min_peers=10):
    """Rank exact profiles, not blended players. Pool peers or use role-relative ranks.

    Candidate filters are applied AFTER benchmark creation. Deduplication happens
    only after global sorting, and never changes the peer population.
    """
    if benchmark not in ('pooled','within_position') or direction not in ('highest','lowest') or min_minutes<1 or top_k<1 or benchmark_minutes<1 or min_peers<1:
        raise ValueError('Invalid search settings')
    groups=_cohorts(raw,roles,season)
    criteria,preferences=tuple(criteria),tuple(preferences)
    metrics=list(dict.fromkeys([metric]+[c.metric for c in criteria]+[p.metric for p in preferences]))
    if any(m not in METRICS or METRICS[m][0]=='goalkeeping' for m in metrics):
        raise ValueError('Select shared outfield/distribution statistics, not goalkeeper-specific metrics')
    if (rank_by_fit and (not criteria or preferences)) or len({p.metric for p in preferences})!=len(preferences):
        raise ValueError('Invalid ranking mode or duplicate preferences')
    src=pd.concat(list(groups.values()))
    stats=pd.DataFrame(index=src.index)
    peer=numeric(src,'minutes').ge(benchmark_minutes)
    counts={}
    for m in metrics:
        # Compute within each role first, preserving exact source-column semantics.
        stats[m]=pd.concat([metric_values(g,m) for g in groups.values()]).reindex(src.index)
        if benchmark=='pooled':
            stats['pct__'+m],n=midrank(stats[m],stats.loc[peer,m],min_peers)
            counts[m]={'Combined':n}
        else:
            parts=[]; counts[m]={}
            for role in groups:
                mask=src.index.get_level_values(ROLE)==role
                vals=stats.loc[mask,m]
                pct,n=midrank(vals,stats.loc[mask & peer.to_numpy(),m],min_peers)
                counts[m][role]=n; parts.append(pct)
            stats['pct__'+m]=pd.concat(parts).reindex(src.index)
    if profiles.duplicated(RKEY).any(): raise ValueError('Duplicate catalogue keys')
    meta=profiles.loc[profiles[ROLE].isin(groups)&profiles.season.astype(str).eq(str(season))].copy()
    meta=meta.drop(columns=[c for c in stats.columns if c in meta],errors='ignore')
    # Match the existing single-position recruitment metadata rules.
    if meta.empty: raise ValueError('Selected profiles are absent from the catalogue')
    p=meta.merge(stats.reset_index(),on=RKEY,how='inner',validate='one_to_one')
    p=p.loc[numeric(p,'minutes').ge(min_minutes)]
    if leagues is not None: p=p.loc[p.comp.isin(leagues)]
    if exclude_ended and 'recruitment_excluded' in p: p=p.loc[~p.recruitment_excluded.eq(True).fillna(False)]
    if max_age is not None:
        exact=numeric(p,'age_accepted'); lo=exact.fillna(numeric(p,'age_estimated_lower')); hi=exact.fillna(numeric(p,'age_estimated_upper'))
        p=p.loc[lo.le(hi)&hi.le(max_age)]
    candidates=len(p)
    for c in criteria:
        v=p['pct__'+c.metric]; oriented=v if c.direction=='highest' else 100-v
        p=p.loc[oriented.ge(100-c.percent)].copy()
    if criteria:
        p['criteria_fit']=pd.concat([p['pct__'+c.metric] if c.direction=='highest' else 100-p['pct__'+c.metric] for c in criteria],axis=1).mean(axis=1)
    required=len(p); missing=0
    if preferences:
        scores=score_preferences(p,preferences)
        for col in scores: p[col]=scores[col]
        missing=int(p.weighted_fit.isna().sum())
    sort='weighted_fit' if preferences else 'criteria_fit' if rank_by_fit else metric
    p=p.loc[p[sort].notna()].copy()
    p=p.sort_values([sort,'minutes','player_id','comp',ROLE],ascending=[False if preferences or rank_by_fit else direction=='lowest',False,True,True,True],kind='stable')
    matched=len(p)
    if distinct_players: p=p.drop_duplicates('player_id')
    ranked=len(p); p=p.head(top_k).copy(); p['rank']=np.arange(1,len(p)+1)
    return p,dict(candidates=candidates,required_matches=required,matching_profiles=matched,ranked_population=ranked,
                  missing_weighted=missing,benchmark_profiles=int(peer.sum()),peer_counts=counts)
