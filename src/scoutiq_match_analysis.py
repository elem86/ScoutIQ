"""Read-only match evidence and trailing appearance windows; no model changes."""
from pathlib import Path
import numpy as np
import pandas as pd
from src.scoutiq_criteria_search import METRICS, RATIOS, DIFFERENCES, metric_values, numeric
from src.scoutiq_nine_role_app_support import SCOUTING_METRICS_BY_ROLE, league_label
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_history import UNCLASSIFIED, TREND_COLORS, _season_start

MATCH_COLUMNS = ['match_id','comp','season','date','home_team_id','away_team_id','home_team','away_team']
APPEARANCE_COLUMNS = ['match_id','player_id','team_id','is_starter','position','minutes_played',ROLE]
WINDOWS = (5,10,20)


def required_counts(metric):
    if metric not in METRICS: raise ValueError(f'Unknown metric: {metric}')
    if metric in RATIOS: return RATIOS[metric][:2]
    if metric in DIFFERENCES: return DIFFERENCES[metric]
    if metric in ('goal_assists','goal_assists_p90'): return ('goals','assists')
    return (metric[:-4] if metric.endswith('_p90') else metric,)


COUNTS = sorted({c for m in METRICS for c in required_counts(m)})


def source_paths(root):
    base=Path(root)/'data'/'processed'/'openplay_v0_1_0'
    return base/'player_match_clean.parquet', base/'matches_clean.parquet'


def source_stamp(root):
    return tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in source_paths(root))


def load_player_matches(root, player_id):
    """Read only selected player rows via Parquet predicate pushdown; match dimension is authoritative."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    appearances, matches = source_paths(root)
    schema=pq.read_schema(appearances)
    field=schema.field('player_id').type
    if pa.types.is_integer(field): pid=int(player_id)
    elif pa.types.is_string(field) or pa.types.is_large_string(field): pid=str(player_id)
    else: raise ValueError(f'Unexpected player_id Parquet type: {field}')
    columns=APPEARANCE_COLUMNS+[c for c in COUNTS if c in schema.names]+[c for c in ('comp','season') if c in schema.names]
    a=pd.read_parquet(appearances,columns=columns,filters=[('player_id','==',pid)],engine='pyarrow')
    m=pd.read_parquet(matches,columns=MATCH_COLUMNS,engine='pyarrow')
    return prepare_matches(a,m,player_id)


def canonical_roles(series):
    r=series.astype('string').str.strip().replace({'Wide midfielder':'Winger'})
    return r.where(r.isin(SCOUTING_METRICS_BY_ROLE),UNCLASSIFIED).astype(str)


def prepare_matches(appearances, matches, player_id):
    """One positive-minute row per player/match; fail on conflicting identity/date/team."""
    if not set(APPEARANCE_COLUMNS)<=set(appearances) or not set(MATCH_COLUMNS)<=set(matches):
        raise ValueError('Missing required match source columns')
    a=appearances.loc[appearances.player_id.astype(str).eq(str(player_id))].copy()
    m=matches[MATCH_COLUMNS].copy()
    if a[['match_id','player_id','team_id']].isna().any().any() or m.match_id.isna().any():
        raise ValueError('Missing match identity')
    a['match_id']=a.match_id.astype(str); m['match_id']=m.match_id.astype(str)
    if a.duplicated(['match_id','player_id']).any() or m.match_id.duplicated().any():
        raise ValueError('Duplicate player-match or match dimension key')
    a=a.merge(m,on='match_id',how='left',validate='many_to_one',indicator=True,suffixes=('_record',''))
    if not a['_merge'].eq('both').all(): raise ValueError('Unmatched appearance in match dimension')
    for c in ('comp','season'):
        if c+'_record' in a and not a[c+'_record'].astype(str).eq(a[c].astype(str)).all():
            raise ValueError(f'Conflicting appearance {c}')
    if a[['comp','season','home_team_id','away_team_id']].isna().any().any(): raise ValueError('Missing match metadata')
    a['comp']=a.comp.astype(str); a['season']=a.season.astype(str)
    for s in a.season.unique(): _season_start(s)
    a['date']=pd.to_datetime(a.date,errors='coerce',utc=True).dt.tz_convert(None)
    if a.date.isna().any(): raise ValueError('Missing or invalid match date')
    home=a.team_id.astype(str).eq(a.home_team_id.astype(str)); away=a.team_id.astype(str).eq(a.away_team_id.astype(str))
    if not (home ^ away).all(): raise ValueError('Player team does not uniquely match fixture')
    a['team']=a.home_team.where(home,a.away_team).fillna('Unknown')
    a['opponent']=a.away_team.where(home,a.home_team).fillna('Unknown')
    a['venue']=np.where(home,'Home','Away')
    a['minutes']=numeric(a,'minutes_played')
    if a.minutes.isna().any() or a.minutes.lt(0).any() or not a.minutes.mod(1).eq(0).all(): raise ValueError('Invalid match minutes')
    a=a.loc[a.minutes.gt(0)].copy()
    a[ROLE]=canonical_roles(a[ROLE])
    # Keep missing/invalid source events as missing; never turn them into zero.
    for c in COUNTS:
        if c in a:
            v=numeric(a,c); a[c]=v.where(v.ge(0))
    a['starter']=a.is_starter.astype('string').str.lower().map({'true':'Starter','false':'Substitute','1':'Starter','0':'Substitute','1.0':'Starter','0.0':'Substitute'}).fillna('Unknown')
    return a.sort_values(['date','match_id'],kind='stable').reset_index(drop=True)


def reconcile_usage(matches, usage, player_id):
    """Compare all positive minutes by exact competition/season/consolidated role."""
    cols=['comp','season','player_id',ROLE,'minutes']
    if not set(cols)<=set(usage): raise ValueError('Missing position usage columns')
    u=usage.loc[usage.player_id.astype(str).eq(str(player_id)),cols].copy()
    for c in ('comp','season','player_id',ROLE): u[c]=u[c].astype(str)
    if u.duplicated(cols[:-1]).any(): raise ValueError('Duplicate usage keys')
    u['minutes']=numeric(u,'minutes')
    if u.minutes.isna().any() or u.minutes.lt(0).any(): raise ValueError('Invalid usage minutes')
    u[ROLE]=canonical_roles(u[ROLE]); u=u.loc[u.minutes.gt(0)]
    keys=['comp','season',ROLE]
    expected=u.groupby(keys,as_index=False).minutes.sum()
    actual=matches.groupby(keys,as_index=False).minutes.sum()
    # Pandas with Arrow-backed strings can fail to merge two empty key arrays
    # (zero chunks with no inferred Arrow type). Empty evidence has an explicit
    # reconciliation outcome; do not call merge for either empty side.
    if expected.empty and actual.empty:
        return 0
    if expected.empty or actual.empty:
        raise ValueError('Match minutes do not reconcile with recorded-position usage; check local source artifacts')
    check=expected.merge(actual,on=keys,how='outer',indicator=True,suffixes=('_usage','_matches'),validate='one_to_one')
    if not check['_merge'].eq('both').all() or not np.isclose(check.minutes_usage,check.minutes_matches,rtol=0,atol=1e-6).all():
        raise ValueError('Match minutes do not reconcile with recorded-position usage; check local source artifacts')
    return len(check)


def filter_matches(matches, *, comp=None, season=None, role=None):
    f=matches.copy()
    if comp is not None: f=f.loc[f.comp.eq(str(comp))]
    if season is not None: f=f.loc[f.season.eq(str(season))]
    if role is not None: f=f.loc[f[ROLE].eq(role)]
    return f.sort_values(['date','match_id'],kind='stable').reset_index(drop=True)


def available_metrics(frame, role=None):
    # GK-only metrics are only offered for a GK-only scope.
    gk=role=='Goalkeeper' or (role is None and not frame.empty and frame[ROLE].eq('Goalkeeper').all())
    return [m for m,(cat,_) in METRICS.items() if (cat!='goalkeeping' or gk) and all(c in frame and numeric(frame,c).notna().any() for c in required_counts(m))]


def _validate_metrics(metrics):
    ms=list(dict.fromkeys(metrics))
    if not 1<=len(ms)<=6 or any(m not in METRICS for m in ms): raise ValueError('Select one to six registered metrics')
    return ms


def _values(frame, metric, *, match=False):
    if not all(c in frame for c in required_counts(metric)): return pd.Series(np.nan,index=frame.index,dtype=float)
    if match and metric in RATIOS:
        a,b,_=RATIOS[metric]; a,b=numeric(frame,a),numeric(frame,b)
        return 100*a.div(b.where(b.gt(0)&a.ge(0)&a.le(b)))
    return metric_values(frame,metric)


def match_values(frame, metrics):
    out=frame.copy()
    for m in _validate_metrics(metrics):
        out['value__'+m]=_values(frame,m,match=True)
    return out


def _aggregate(frame, metrics, *, window=None):
    """Float64 additive totals; strict complete evidence per metric/window."""
    cols=sorted({c for m in metrics for c in required_counts(m)})
    # Invalid per-appearance ratio counts must not cancel across appearances.
    result=pd.DataFrame(index=frame.index if window else [0]); mins=numeric(frame,'minutes')
    def total(v):
        if window: return v.rolling(window,min_periods=window).sum()
        return pd.Series([v.sum(min_count=len(v)) if len(v) else np.nan])
    result['minutes']=total(mins)
    for c in cols:
        v=numeric(frame,c); result[c]=total(v.where(v.ge(0)))
    for m in metrics:
        if m in RATIOS:
            a,b,_=RATIOS[m]; n,d=numeric(frame,a),numeric(frame,b)
            valid=n.notna()&d.notna()&n.ge(0)&d.ge(0)&n.le(d)
            valid_count=total(valid.astype(float))
            good=valid_count.eq(window if window else len(frame))
            result['value__'+m]=_values(result,m).where(good)
        else:
            result['value__'+m]=_values(result,m)
    return result[['minutes']+['value__'+m for m in metrics]]


def rolling_performance(frame, metrics, window):
    ms=_validate_metrics(metrics)
    if window not in WINDOWS: raise ValueError('Window must be 5, 10 or 20 appearances')
    f=frame.sort_values(['date','match_id'],kind='stable').reset_index(drop=True)
    result=f[['date','match_id','team','opponent','comp','season',ROLE,'minutes']].rename(columns={'minutes':'match_minutes'}).copy()
    result['appearance']=np.arange(1,len(f)+1)
    agg=_aggregate(f,ms,window=window)
    result['window_minutes']=agg.minutes
    for m in ms: result['value__'+m]=agg['value__'+m]
    return result


def rolling_display(frame, metrics, window, *, display_limit=None, include_partial=True):
    """Calculate on the entire filtered history, then select display endpoints.

    Partial warm-up windows are optional and explicitly identified;
    full-window calculations and strict missing-evidence rules are unchanged.
    """
    ms=_validate_metrics(metrics)
    if display_limit is not None and (not isinstance(display_limit,int) or display_limit<1):
        raise ValueError('Display limit must be a positive integer or None')
    f=frame.sort_values(['date','match_id'],kind='stable').reset_index(drop=True)
    r=rolling_performance(f,ms,window)
    r['window_appearances']=np.minimum(r.appearance,window)
    r['window_target']=window
    r['window_complete']=r.window_appearances.eq(window)
    if include_partial:
        for i in range(min(len(f),window-1)):
            a=_aggregate(f.iloc[:i+1],ms).iloc[0]
            r.loc[i,'window_minutes']=a.minutes
            for m in ms: r.loc[i,'value__'+m]=a['value__'+m]
    # Select the requested recent endpoints first, not a different set of
    # matches with valid metrics. Missing evidence stays visible as gaps.
    if display_limit is not None: r=r.tail(display_limit)
    if not include_partial: r=r.loc[r.window_complete]
    return r.reset_index(drop=True)


def recent_form(frame, metrics, window):
    ms=_validate_metrics(metrics)
    if window not in WINDOWS: raise ValueError('Window must be 5, 10 or 20 appearances')
    f=frame.sort_values(['date','match_id'],kind='stable').tail(window).reset_index(drop=True)
    if f.empty: return {'appearances':0,'minutes':0,'start':None,'end':None,'complete':False,'values':{m:np.nan for m in ms}}
    a=_aggregate(f,ms).iloc[0]
    return dict(appearances=len(f),minutes=float(a.minutes),start=f.date.iloc[0],end=f.date.iloc[-1],complete=len(f)==window,values={m:float(a['value__'+m]) for m in ms})


def consistency(frame, metrics, min_minutes=30):
    """Unweighted match-level distribution, not a quality or consistency score."""
    if min_minutes<1: raise ValueError('Minimum minutes must be positive')
    ms=_validate_metrics(metrics); f=frame.loc[frame.minutes.ge(min_minutes)]
    vals=match_values(f,ms); rows=[]
    for m in ms:
        v=vals['value__'+m].dropna(); n=len(v)
        q=v.quantile([.25,.5,.75]) if n else pd.Series({.25:np.nan,.5:np.nan,.75:np.nan})
        rows.append(dict(metric=m,eligible_matches=len(f),valid_matches=n,median=q[.5],q25=q[.25] if n>=3 else np.nan,q75=q[.75] if n>=3 else np.nan,iqr=q[.75]-q[.25] if n>=3 else np.nan,std=v.std(ddof=1) if n>=3 else np.nan))
    return pd.DataFrame(rows)


def metric_unit(m, *, rolling=False):
    if m in RATIOS: return 'Percentage (%)'
    if m.endswith('_p90'): return 'Per 90 minutes'
    return 'Window total' if rolling else 'Match total'


def performance_figure(frame, metrics, *, rolling=False, labels=None, separate_scales=False):
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    ms=_validate_metrics(metrics); labels=labels or {}; panels={}
    for m in ms: panels.setdefault(m if separate_scales else metric_unit(m,rolling=rolling),[]).append(m)
    n=len(panels); fig=make_subplots(rows=n,cols=1,shared_xaxes=True,vertical_spacing=min(.08,.25/max(n-1,1)))
    f=frame.sort_values(['date','match_id'],kind='stable'); x=f.appearance.to_numpy() if rolling and 'appearance' in f else np.arange(1,len(f)+1)
    mins=f['window_minutes' if rolling else 'minutes']; custom=[[d.strftime('%Y-%m-%d'),str(t),str(o),league_label(c),str(r),float(v)] for d,t,o,c,r,v in zip(f.date,f.team,f.opponent,f.comp,f[ROLE],mins)]
    marker_symbols='circle'
    window_hover=''
    if rolling and {'window_appearances','window_target','window_complete'}<=set(f):
        marker_symbols=['circle' if complete else 'circle-open' for complete in f.window_complete]
        for row,count,target,complete in zip(custom,f.window_appearances,f.window_target,f.window_complete):
            row.extend([int(count),int(target),'Full' if complete else 'Partial'])
        window_hover='<br>Window: %{customdata[6]} / %{customdata[7]} appearances (%{customdata[8]})'
    for i,(unit,members) in enumerate(panels.items(),1):
        for m in members:
            fig.add_trace(go.Scatter(x=x,y=f['value__'+m],name=labels.get(m,m),mode='lines+markers',connectgaps=False,line=dict(color=TREND_COLORS[ms.index(m)],width=2),marker=dict(size=6,symbol=marker_symbols),customdata=custom,hovertemplate='Date: %{customdata[0]}<br>%{customdata[1]} vs %{customdata[2]}<br>%{customdata[3]} · %{customdata[4]}<br>Minutes: %{customdata[5]:,.0f}'+window_hover+'<br>Value: %{y:.2f}<extra>%{fullData.name}</extra>'),row=i,col=1)
        fig.update_yaxes(title_text=(labels.get(unit,unit) if separate_scales else unit),row=i,col=1)
        if metric_unit(members[0],rolling=rolling)=='Percentage (%)': fig.update_yaxes(range=[0,100],row=i,col=1)
    if len(f):
        ticks=np.unique(np.linspace(0,len(f)-1,min(10,len(f)),dtype=int))
        fig.update_xaxes(tickmode='array',tickvals=x[ticks],ticktext=f.date.iloc[ticks].dt.strftime('%d %b %y').tolist(),row=n,col=1,title_text='Recorded appearances (chronological)')
    fig.update_layout(template='plotly_dark',height=420 if n==1 else 250*n+120,margin=dict(l=25,r=25,t=20,b=45),legend=dict(orientation='h',yanchor='top',y=-.19 if n==1 else -.08),hovermode='closest')
    return fig
