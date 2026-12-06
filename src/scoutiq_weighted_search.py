"""Weighted recruitment search, isolated from the signed report evidence module."""
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY, ROLE
from src.scoutiq_criteria_search import METRICS, scope_raw, numeric, metric_values, midrank
from src.scoutiq_recruitment_weights import score_preferences

def search_profiles(raw, profiles, *, role, season, metric, direction='highest', criteria=(),
                    leagues=None, min_minutes=900, max_age=None, exclude_ended=False,
                    distinct_players=True, top_k=20, rank_by_fit=False, benchmark_minutes=900, min_peers=10, preferences=()):
    """Filter candidates; benchmark all leagues independently; rank eligible rows.

    Criteria are ANDed on unrounded numeric percentiles. Fit is an optional
    unweighted mean of direction-adjusted percentiles, not an ability score.
    """
    if metric not in METRICS or direction not in ('highest','lowest') or min_minutes<1 or top_k<1:
        raise ValueError('Invalid search settings')
    criteria=tuple(criteria)
    preferences=tuple(preferences)
    if preferences and (rank_by_fit or len({p.metric for p in preferences})!=len(preferences) or any(p.metric not in METRICS for p in preferences)):
        raise ValueError('Invalid weighted ranking settings')
    if rank_by_fit and not criteria: raise ValueError('Fit ranking needs criteria')
    metrics=list(dict.fromkeys([metric]+[c.metric for c in criteria]+[p.metric for p in preferences]))
    if role!='Goalkeeper' and any(METRICS[m][0]=='goalkeeping' for m in metrics):
        raise ValueError('Goalkeeping features require goalkeeper role')
    src=scope_raw(raw,role,season)
    peer_mask=numeric(src,'minutes').ge(benchmark_minutes)
    stats=pd.DataFrame(index=src.index); counts={}
    for m in metrics:
        stats[m]=metric_values(src,m)
        stats['pct__'+m],counts[m]=midrank(stats[m],stats.loc[peer_mask,m],min_peers)
    if profiles.duplicated(RKEY).any(): raise ValueError('Duplicate catalogue keys')
    meta=profiles.loc[profiles[ROLE].eq(role)&profiles.season.astype(str).eq(str(season))].copy()
    meta=meta.drop(columns=[c for c in stats.columns if c in meta],errors='ignore')
    p=meta.merge(stats.reset_index(),on=RKEY,how='inner',validate='one_to_one')
    p=p.loc[numeric(p,'minutes').ge(min_minutes)]
    if leagues is not None: p=p.loc[p.comp.isin(leagues)]
    if exclude_ended and 'recruitment_excluded' in p:
        p=p.loc[~p.recruitment_excluded.eq(True).fillna(False)]
    if max_age is not None:
        exact=numeric(p,'age_accepted'); lo=exact.fillna(numeric(p,'age_estimated_lower')); hi=exact.fillna(numeric(p,'age_estimated_upper'))
        p=p.loc[lo.le(hi)&hi.le(max_age)]
    n_candidates=len(p)
    fit=[]
    for c in criteria:
        pct=p['pct__'+c.metric]
        oriented=pct if c.direction=='highest' else 100-pct
        p=p.loc[oriented.ge(100-c.percent)].copy()
        fit.append((c.metric,c.direction))
    if criteria:
        p['criteria_fit']=pd.concat([p['pct__'+m] if d=='highest' else 100-p['pct__'+m] for m,d in fit],axis=1).mean(axis=1)
    n_required=len(p)
    missing_weighted=0
    if preferences:
        scores=score_preferences(p,preferences)
        for col in scores: p[col]=scores[col]
        missing_weighted=int(p.weighted_fit.isna().sum())
    sort_col='weighted_fit' if preferences else ('criteria_fit' if rank_by_fit else metric)
    p=p.loc[p[sort_col].notna()].copy()
    p=p.sort_values([sort_col,'minutes','player_id','comp'],ascending=[False if (rank_by_fit or preferences) else direction=='lowest',False,True,True],kind='stable')
    n_matches=len(p)
    if distinct_players: p=p.drop_duplicates('player_id')
    n_ranked=len(p)
    p=p.head(top_k).copy(); p['rank']=np.arange(1,len(p)+1)
    return p,dict(candidates=n_candidates,matching_profiles=n_matches,ranked_population=n_ranked,benchmark_profiles=int(peer_mask.sum()),peer_counts=counts,required_matches=n_required,missing_weighted=missing_weighted)
