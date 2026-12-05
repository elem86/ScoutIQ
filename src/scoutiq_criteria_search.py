"""Descriptive recruitment search. No ML fitting, similarity or database writes."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY, ROLE

# Notebook 16B feature registry: source counts, original benchmark rules.
METRICS = {'goals_p90': ('finishing', 'higher'),
 'non_penalty_goals_p90': ('finishing', 'higher'),
 'xg_p90': ('finishing', 'higher'),
 'npxg_p90': ('finishing', 'higher'),
 'shots_p90': ('finishing', 'context'),
 'shots_on_target_p90': ('finishing', 'higher'),
 'shots_inside_box_p90': ('finishing', 'higher'),
 'big_chances_p90': ('finishing', 'higher'),
 'big_chances_missed_p90': ('finishing', 'context'),
 'assists_p90': ('creation', 'higher'),
 'xa_p90': ('creation', 'higher'),
 'key_passes_p90': ('creation', 'higher'),
 'big_chances_created_p90': ('creation', 'higher'),
 'passes_into_box_p90': ('creation', 'higher'),
 'crosses_completed_p90': ('creation', 'higher'),
 'through_balls_completed_p90': ('creation', 'higher'),
 'touches_p90': ('distribution', 'context'),
 'passes_p90': ('distribution', 'context'),
 'passes_completed_p90': ('distribution', 'higher'),
 'progressive_passes_p90': ('distribution', 'higher'),
 'passes_final_third_p90': ('distribution', 'higher'),
 'long_balls_completed_p90': ('distribution', 'higher'),
 'dribbles_p90': ('ball_carrying', 'context'),
 'dribbles_completed_p90': ('ball_carrying', 'higher'),
 'fouls_won_p90': ('ball_carrying', 'higher'),
 'dispossessed_p90': ('ball_carrying', 'lower'),
 'miscontrols_p90': ('ball_carrying', 'lower'),
 'tackles_p90': ('defending', 'context'),
 'tackles_won_p90': ('defending', 'higher'),
 'interceptions_p90': ('defending', 'higher'),
 'clearances_p90': ('defending', 'context'),
 'shot_blocks_p90': ('defending', 'context'),
 'pass_blocks_p90': ('defending', 'context'),
 'ball_recoveries_p90': ('defending', 'higher'),
 'aerials_p90': ('defending', 'context'),
 'aerials_won_p90': ('defending', 'higher'),
 'dribbled_past_p90': ('defending', 'lower'),
 'fouls_committed_p90': ('discipline', 'lower'),
 'yellow_cards_p90': ('discipline', 'lower'),
 'red_cards_p90': ('discipline', 'lower'),
 'errors_leading_to_shot_p90': ('discipline', 'lower'),
 'errors_leading_to_goal_p90': ('discipline', 'lower'),
 'saves_p90': ('goalkeeping', 'context'),
 'claims_p90': ('goalkeeping', 'context'),
 'claims_failed_p90': ('goalkeeping', 'lower'),
 'punches_p90': ('goalkeeping', 'context'),
 'keeper_sweeper_p90': ('goalkeeping', 'context'),
 'smothers_p90': ('goalkeeping', 'context'),
 'keeper_pickups_p90': ('goalkeeping', 'context'),
 'goal_kicks_p90': ('goalkeeping', 'context'),
 'keeper_throws_p90': ('goalkeeping', 'context'),
 'pass_accuracy_pct_benchmark': ('efficiency', 'higher'),
 'cross_accuracy_pct_benchmark': ('efficiency', 'higher'),
 'long_ball_accuracy_pct_benchmark': ('efficiency', 'higher'),
 'through_ball_accuracy_pct_benchmark': ('efficiency', 'higher'),
 'dribble_success_pct_benchmark': ('efficiency', 'higher'),
 'tackle_success_pct_benchmark': ('efficiency', 'higher'),
 'aerial_success_pct_benchmark': ('efficiency', 'higher'),
 'shot_on_target_pct_benchmark': ('efficiency', 'higher'),
 'npg_minus_npxg_p90': ('outcome_difference', 'context'),
 'assists_minus_xa_p90': ('outcome_difference', 'context')}
RATIOS = {
    'pass_accuracy_pct_benchmark': ('passes_completed','passes',20),
    'cross_accuracy_pct_benchmark': ('crosses_completed','crosses',10),
    'long_ball_accuracy_pct_benchmark': ('long_balls_completed','long_balls',10),
    'through_ball_accuracy_pct_benchmark': ('through_balls_completed','through_balls',10),
    'dribble_success_pct_benchmark': ('dribbles_completed','dribbles',10),
    'tackle_success_pct_benchmark': ('tackles_won','tackles',10),
    'aerial_success_pct_benchmark': ('aerials_won','aerials',10),
    'shot_on_target_pct_benchmark': ('shots_on_target','shots',10),
}
DIFFERENCES = {'npg_minus_npxg_p90':('non_penalty_goals','npxg'),
               'assists_minus_xa_p90':('assists','xa')}
METRICS['goal_assists_p90']=('creation','higher')
for m in ('goals','assists','xg','xa','goal_assists'):
    METRICS[m]=('season totals','higher')


def numeric(frame, col):
    if col not in frame: return pd.Series(np.nan, index=frame.index, dtype=float)
    v=pd.to_numeric(frame[col],errors='coerce').astype(float)
    return v.where(np.isfinite(v))


def metric_values(frame, metric):
    """Recompute from positive-minute additive totals, including merged Winger.

    Existing derived value is used only if its required source columns are absent
    altogether; a missing count in a present column is never filled with zero.
    Goalkeeping features are restricted to GK in available_metrics.
    """
    if metric not in METRICS: raise ValueError(f'Unknown metric: {metric}')
    mins=numeric(frame,'minutes').where(lambda v:v.gt(0))
    if metric in RATIOS:
        a,b,n=RATIOS[metric]
        if a not in frame or b not in frame: return numeric(frame,metric)
        a,b=numeric(frame,a),numeric(frame,b)
        return 100*a.div(b.where(b.ge(n)&a.ge(0)&a.le(b)))
    if metric in DIFFERENCES:
        a,b=DIFFERENCES[metric]
        if a not in frame or b not in frame: return numeric(frame,metric)
        return 90*(numeric(frame,a)-numeric(frame,b)).div(mins)
    if metric in ('goal_assists','goal_assists_p90'):
        v=numeric(frame,'goals')+numeric(frame,'assists')
        return v if metric=='goal_assists' else 90*v.div(mins)
    if metric.endswith('_p90'):
        base=metric[:-4]
        if base not in frame: return numeric(frame,metric)
        return 90*numeric(frame,base).div(mins)
    return numeric(frame,metric)


def available_metrics(raw, role, season):
    cohort=scope_raw(raw,role,season)
    return [m for m,(cat,_) in METRICS.items()
            if (cat!='goalkeeping' or role=='Goalkeeper')
            and metric_values(cohort,m).notna().any()]


def scope_raw(raw,role,season):
    if raw is None or not isinstance(raw.index,pd.MultiIndex) or list(raw.index.names)!=RKEY or not raw.index.is_unique:
        raise ValueError('Unique exact four-part recorded-position data required')
    mask=(raw.index.get_level_values(ROLE)==role)&(raw.index.get_level_values('season').astype(str)==str(season))
    return raw.loc[mask & numeric(raw,'minutes').gt(0).to_numpy()]


def midrank(values, peer, min_peers=10):
    """Same empirical midrank as profile scouting percentiles; finite peers only."""
    x=values.to_numpy(dtype=float); p=peer.to_numpy(dtype=float)
    p=np.sort(p[np.isfinite(p)])
    out=np.full(len(x),np.nan)
    valid=np.isfinite(x)
    if len(p)>=min_peers:
        out[valid]=50*(np.searchsorted(p,x[valid],side='left')+np.searchsorted(p,x[valid],side='right'))/len(p)
    return pd.Series(out,index=values.index),len(p)


@dataclass(frozen=True)
class Criterion:
    metric: str
    direction: str  # highest or lowest numeric values
    percent: float
    def __post_init__(self):
        if self.metric not in METRICS or self.direction not in ('highest','lowest') or not 0 < self.percent <=100:
            raise ValueError('Invalid percentile criterion')


def search_profiles(raw, profiles, *, role, season, metric, direction='highest', criteria=(),
                    leagues=None, min_minutes=900, max_age=None, exclude_ended=False,
                    distinct_players=True, top_k=20, rank_by_fit=False, benchmark_minutes=900, min_peers=10):
    """Filter candidates; benchmark all leagues independently; rank eligible rows.

    Criteria are ANDed on unrounded numeric percentiles. Fit is an optional
    unweighted mean of direction-adjusted percentiles, not an ability score.
    """
    if metric not in METRICS or direction not in ('highest','lowest') or min_minutes<1 or top_k<1:
        raise ValueError('Invalid search settings')
    criteria=tuple(criteria)
    if rank_by_fit and not criteria: raise ValueError('Fit ranking needs criteria')
    metrics=list(dict.fromkeys([metric]+[c.metric for c in criteria]))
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
    sort_col='criteria_fit' if rank_by_fit else metric
    p=p.loc[p[sort_col].notna()].copy()
    p=p.sort_values([sort_col,'minutes','player_id','comp'],ascending=[False if rank_by_fit else direction=='lowest',False,True,True],kind='stable')
    n_matches=len(p)
    if distinct_players: p=p.drop_duplicates('player_id')
    n_ranked=len(p)
    p=p.head(top_k).copy(); p['rank']=np.arange(1,len(p)+1)
    return p,dict(candidates=n_candidates,matching_profiles=n_matches,ranked_population=n_ranked,benchmark_profiles=int(peer_mask.sum()),peer_counts=counts)
