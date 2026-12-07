"""Read-only team profiles from cleaned fixture and player-match evidence.

All rates are per recorded fixture, not per player-minute or possession.
No inference of tactics, live standings, or team event completeness beyond
explicit recorded coverage checks. Missing event evidence remains missing.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROLE = 'position_group_observed'
FIXTURE = ['match_id','comp','season','date','home_team_id','away_team_id',
           'home_team','away_team','home_score','away_score']
APPEARANCE = ['match_id','team_id','player_id','player','minutes_played','is_starter',ROLE]
COUNTS = ['xg','npxg','shots','shots_on_target','shots_inside_box','big_chances',
          'passes','passes_completed','progressive_passes','passes_final_third',
          'passes_into_box','long_balls','crosses','key_passes','dribbles_completed',
          'tackles','interceptions','clearances','ball_recoveries','shot_blocks',
          'aerials','aerials_won','fouls_committed']
RATIO_PAIRS = [('passes_completed','passes'),('shots_on_target','shots'),('aerials_won','aerials')]
# metric: (plain-language name, category, calculation, numerator, denominator)
METRICS = {
    'gf': ('Goals scored / match','Results','mean','goals_for',None),
    'ga': ('Goals conceded / match','Results','mean','goals_against',None),
    'ppg': ('Points / match','Results','mean','points',None),
    'xgf': ('Expected goals / match','Attack','mean','xg',None),
    'xga': ('Expected goals against / match','Attack','mean','opp_xg',None),
    'xgd': ('Expected goal difference / match','Attack','mean','xg_difference',None),
    'shots': ('Shots / match','Attack','mean','shots',None),
    'shots_against': ('Shots faced / match','Attack','mean','opp_shots',None),
    'box_shots': ('Shots inside box / match','Attack','mean','shots_inside_box',None),
    'big_chances': ('Big chances / match','Attack','mean','big_chances',None),
    'xg_per_shot': ('Expected goals / shot','Attack','ratio','xg','shots'),
    'shot_accuracy': ('Shots on target (%)','Attack','percent','shots_on_target','shots'),
    'passes': ('Passes / match','Distribution','mean','passes',None),
    'pass_accuracy': ('Pass completion (%)','Distribution','percent','passes_completed','passes'),
    'pass_share': ('Share of both teams’ passes (%)','Distribution','percent','paired_passes','combined_passes'),
    'progressive': ('Progressive passes / match','Distribution','mean','progressive_passes',None),
    'final_third': ('Final-third passes / match','Distribution','mean','passes_final_third',None),
    'long_share': ('Long balls / 100 passes','Distribution','percent','long_balls','passes'),
    'crosses': ('Crosses / match','Distribution','mean','crosses',None),
    'box_passes': ('Passes into box / match','Creation','mean','passes_into_box',None),
    'key_passes': ('Key passes / match','Creation','mean','key_passes',None),
    'dribbles': ('Completed dribbles / match','Creation','mean','dribbles_completed',None),
    'tackles': ('Tackles / match','Defending','mean','tackles',None),
    'interceptions': ('Interceptions / match','Defending','mean','interceptions',None),
    'recoveries': ('Ball recoveries / match','Defending','mean','ball_recoveries',None),
    'clearances': ('Clearances / match','Defending','mean','clearances',None),
    'blocks': ('Shot blocks / match','Defending','mean','shot_blocks',None),
    'aerials': ('Aerial duels / match','Defending','mean','aerials',None),
    'aerial_success': ('Aerial duels won (%)','Defending','percent','aerials_won','aerials'),
    'fouls': ('Fouls committed / match','Defending','mean','fouls_committed',None),
}
DEFAULT_RADAR = ['xgf','shots','progressive','pass_accuracy','crosses','key_passes','recoveries','aerials']
MIN_PEERS=5
MIN_MATCHES=5
MIN_COVERAGE=.8


def source_paths(root):
    p=Path(root)/'data'/'processed'/'openplay_v0_1_0'
    return p/'matches_clean.parquet',p/'player_match_clean.parquet'


def source_stamp(root):
    return tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in source_paths(root))


def numeric(frame,col):
    if col not in frame: return pd.Series(np.nan,index=frame.index,dtype=float)
    v=pd.to_numeric(frame[col],errors='coerce').astype(float)
    return v.where(np.isfinite(v))


def read_fixtures(root):
    import pyarrow.parquet as pq
    p,_=source_paths(root)
    names=pq.read_schema(p).names
    return pd.read_parquet(p,columns=FIXTURE+[c for c in ('home_formation','away_formation') if c in names],engine='pyarrow')


def load_scope(root, fixtures, comp, season):
    """Parquet filter uses the original match ID dtype; never read unrelated seasons."""
    import pyarrow.parquet as pq
    _,p=source_paths(root)
    m=fixtures.loc[fixtures.comp.astype(str).eq(str(comp))&fixtures.season.astype(str).eq(str(season))].copy()
    if m.empty: raise ValueError('No recorded fixtures in this competition-season.')
    schema=pq.read_schema(p)
    import pyarrow as pa
    field=schema.field('match_id').type
    if pa.types.is_integer(field): ids=[int(x) for x in m.match_id]
    elif pa.types.is_string(field) or pa.types.is_large_string(field): ids=[str(x) for x in m.match_id]
    else: raise ValueError('Unexpected match ID data type.')
    cols=APPEARANCE+[c for c in COUNTS if c in schema.names]+[c for c in ('comp','season') if c in schema.names]
    a=pd.read_parquet(p,columns=cols,filters=[('match_id','in',ids)],engine='pyarrow')
    return prepare_scope(m,a)


def prepare_scope(fixtures, appearances):
    if not set(FIXTURE)<=set(fixtures) or not set(APPEARANCE)<=set(appearances):
        raise ValueError('Required fixture or appearance source columns unavailable.')
    m=fixtures.copy(); a=appearances.copy()
    if m.empty: raise ValueError('No recorded fixtures.')
    if m[FIXTURE[:6]].isna().any().any() or a[['match_id','team_id','player_id']].isna().any().any():
        raise ValueError('Missing fixture/player identity.')
    for c in ('match_id','comp','season','home_team_id','away_team_id'): m[c]=m[c].astype(str)
    for c in ('match_id','team_id','player_id'): a[c]=a[c].astype(str)
    if m[['comp','season']].drop_duplicates().shape[0]!=1:
        raise ValueError('Team scope must be one competition-season.')
    if m.match_id.duplicated().any() or a.duplicated(['match_id','player_id']).any():
        raise ValueError('Duplicate fixture or player-match key.')
    if m.home_team_id.eq(m.away_team_id).any(): raise ValueError('Fixture has identical teams.')
    m['date']=pd.to_datetime(m.date,errors='coerce',utc=True).dt.tz_convert(None)
    if m.date.isna().any(): raise ValueError('Invalid fixture date.')
    for c in ('home_score','away_score'):
        v=numeric(m,c)
        if not (v.notna()&v.ge(0)&v.mod(1).eq(0)).all(): raise ValueError('Invalid recorded score.')
        m[c]=v
    meta=m[['match_id','comp','season','home_team_id','away_team_id']]
    a=a.merge(meta,on='match_id',how='left',validate='many_to_one',indicator=True,suffixes=('_appearance',''))
    if not a['_merge'].eq('both').all(): raise ValueError('Appearance without matching fixture.')
    for c in ('comp','season'):
        if c+'_appearance' in a and not a[c+'_appearance'].astype(str).eq(a[c]).all():
            raise ValueError('Conflicting appearance competition or season.')
    if not (a.team_id.eq(a.home_team_id)^a.team_id.eq(a.away_team_id)).all():
        raise ValueError('Appearance team does not match its fixture.')
    a['minutes']=numeric(a,'minutes_played')
    if not (a.minutes.notna()&a.minutes.ge(0)&a.minutes.mod(1).eq(0)).all():
        raise ValueError('Invalid appearance minutes.')
    a['starter']=a.is_starter.astype('string').str.lower().map({'true':True,'false':False,'1':True,'0':False,'1.0':True,'0.0':False})
    for c in COUNTS:
        v=numeric(a,c); a[c]=v.where(v.ge(0))
    # Invalid per-player ratios cannot be masked by other players' totals.
    for n,d in RATIO_PAIRS:
        invalid=a[n].notna()&a[d].notna()&a[n].gt(a[d])
        a.loc[invalid,n]=np.nan
    key=['match_id','team_id']; grouped=a.groupby(key,sort=False)
    coverage=grouped.agg(recorded_players=('player_id','size'),recorded_starters=('starter',lambda s:s.eq(True).sum()),known_starters=('starter','count'),player_minutes=('minutes','sum'))
    sums=grouped[COUNTS].sum(min_count=1)
    counts=grouped[COUNTS].count()
    sums=sums.where(counts.eq(coverage.recorded_players,axis=0))
    event=coverage.join(sums).reset_index()
    # Eleven identified starters is a conservative screen, not proof that all
    # substitutes or every event are present. Include zero-minute event rows.
    event['event_coverage']=(event.recorded_starters.eq(11)&event.known_starters.eq(event.recorded_players)&event.player_minutes.gt(0)).astype('boolean')
    event.loc[~event.event_coverage,COUNTS]=np.nan
    sides=[]
    for side,opp in [('home','away'),('away','home')]:
        d=m[['match_id','comp','season','date']].copy()
        for dest,src in [('team_id',f'{side}_team_id'),('team',f'{side}_team'),('opponent_id',f'{opp}_team_id'),('opponent',f'{opp}_team'),('goals_for',f'{side}_score'),('goals_against',f'{opp}_score')]: d[dest]=m[src]
        d['venue']=side.title(); d['formation']=m[f'{side}_formation'] if f'{side}_formation' in m else None
        sides.append(d)
    f=pd.concat(sides,ignore_index=True).merge(event,on=key,how='left',validate='one_to_one')
    # A fixture side without appearance rows has an unknown join result.
    # Nullable Boolean comparisons propagate pd.NA; explicitly mark those
    # sides as uncovered, while leaving all missing event counts as NaN.
    f['event_coverage']=f.event_coverage.eq(True).fillna(False).astype(bool)
    for c in ('recorded_players','recorded_starters','known_starters'): f[c]=pd.to_numeric(f[c],errors='coerce').fillna(0).astype(int)
    opp=f[['match_id','team_id','event_coverage']+COUNTS].rename(columns={'team_id':'opponent_id','event_coverage':'opponent_coverage',**{c:'opp_'+c for c in COUNTS}})
    f=f.merge(opp,on=['match_id','opponent_id'],how='left',validate='one_to_one')
    f['points']=np.select([f.goals_for.gt(f.goals_against),f.goals_for.eq(f.goals_against)],[3,1],default=0)
    f['result']=f.points.map({3:'W',1:'D',0:'L'})
    f['xg_difference']=f.xg-f.opp_xg
    paired=f.passes.notna()&f.opp_passes.notna()
    f['paired_passes']=f.passes.where(paired); f['combined_passes']=(f.passes+f.opp_passes).where(paired)
    f['formation']=f.formation.astype('string').str.strip().replace({'':'Unknown','nan':'Unknown','None':'Unknown'}).fillna('Unknown')
    a[ROLE]=a[ROLE].astype('string').str.strip().replace({'Wide midfielder':'Winger'}).fillna('Unclassified substitute')
    a.loc[a[ROLE].isin(['','Unknown','__UNMAPPED__']),'position_group_observed']='Unclassified substitute'
    return f.sort_values(['date','match_id','team_id'],kind='stable').reset_index(drop=True),a


def metric_summary(frame,metric):
    _,_,kind,n,d=METRICS[metric]; v=numeric(frame,n)
    valid=v.notna()
    if d is not None:
        w=numeric(frame,d); valid &= w.notna()&w.ge(0)&v.ge(0)
        if metric in ('pass_accuracy','shot_accuracy','aerial_success','pass_share'): valid &= v.le(w)
    count=int(valid.sum()); total=len(frame)
    if not count: value=np.nan
    elif kind=='mean': value=float(v[valid].mean())
    else:
        denominator=float(w[valid].sum()); value=float(v[valid].sum()/denominator*(100 if kind=='percent' else 1)) if denominator>0 else np.nan
    return value,count,total


def team_summary(frame):
    """One row per team ID, using metric-specific valid fixture counts."""
    rows=[]
    for team_id,g in frame.groupby('team_id',sort=False):
        last=g.sort_values(['date','match_id'],kind='stable').iloc[-1]
        row=dict(team_id=str(team_id),team=str(last.team),matches=len(g),wins=int(g.result.eq('W').sum()),draws=int(g.result.eq('D').sum()),losses=int(g.result.eq('L').sum()),goals_for=int(g.goals_for.sum()),goals_against=int(g.goals_against.sum()),points=int(g.points.sum()),event_matches=int(g.event_coverage.sum()),paired_event_matches=int((g.event_coverage&g.opponent_coverage).sum()))
        for metric in METRICS:
            row[metric],row['n__'+metric],_=metric_summary(g,metric)
        rows.append(row)
    return pd.DataFrame(rows)


def benchmark(summary, team_id, *, min_matches=MIN_MATCHES,min_coverage=MIN_COVERAGE,min_peers=MIN_PEERS):
    """Same competition-season & venue scope. Numeric percentile is not quality."""
    chosen=summary.loc[summary.team_id.astype(str).eq(str(team_id))]
    if len(chosen)!=1: raise ValueError('Unknown or duplicate team ID.')
    q=chosen.iloc[0]; rows=[]
    for m,(label,category,*_) in METRICS.items():
        n=summary['n__'+m]; vals=numeric(summary,m)
        ok=n.ge(min_matches)&n.ge(summary.matches*min_coverage)&vals.notna()
        peers=vals[ok]; value=q[m]; valid=int(q['n__'+m]); eligible=valid>=min_matches and valid>=q.matches*min_coverage and np.isfinite(value)
        pct=100*((peers<value).sum()+.5*(peers==value).sum())/len(peers) if eligible and len(peers)>=min_peers else np.nan
        rows.append({'Metric ID':m,'Metric':label,'Category':category,'Value':value,'Valid matches':valid,'Recorded matches':int(q.matches),'Peer teams':len(peers),'Percentile':pct,'League median':float(peers.median()) if len(peers)>=min_peers else np.nan})
    return pd.DataFrame(rows)


def squad_minutes(appearances, team_id, match_ids):
    a=appearances.loc[appearances.team_id.eq(str(team_id))&appearances.match_id.isin(set(map(str,match_ids)))&appearances.minutes.gt(0)].copy()
    if a.empty: return pd.DataFrame(columns=['player_id','Player','Role','Minutes','Appearances'])
    names=a.groupby('player_id').player.first()
    t=a.groupby(['player_id',ROLE],as_index=False).agg(Minutes=('minutes','sum'),Appearances=('match_id','nunique')).rename(columns={ROLE:'Role'})
    t['Player']=t.player_id.map(names)
    return t[['player_id','Player','Role','Minutes','Appearances']].sort_values(['Minutes','Player'],ascending=[False,True],kind='stable').reset_index(drop=True)


def recent_matches(frame, n):
    if n not in (5,10,20): raise ValueError('Recent matches must be 5, 10 or 20.')
    return frame.sort_values(['date','match_id'],kind='stable').tail(n).copy()


def formation_summary(frame):
    if frame.empty: return pd.DataFrame(columns=['Formation','Matches','Share (%)'])
    t=frame.formation.value_counts(dropna=False).rename_axis('Formation').reset_index(name='Matches')
    t['Share (%)']=100*t.Matches/len(frame)
    return t
