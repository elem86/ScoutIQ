"""Read-only descriptive visual analytics. No changes to similarity or ML models."""
import numpy as np
import pandas as pd
from src.scoutiq_criteria_search import METRICS, scope_raw, numeric, metric_values, midrank
from src.scoutiq_nine_role_similarity import RKEY, ROLE


def age_mask(frame, age_min=None, age_max=None):
    """Only accepted ages or entirely qualifying estimated age intervals."""
    exact = numeric(frame, 'age_accepted')
    lo = exact.fillna(numeric(frame, 'age_estimated_lower'))
    hi = exact.fillna(numeric(frame, 'age_estimated_upper'))
    mask = lo.le(hi)
    if age_min is not None: mask &= lo.ge(age_min)
    if age_max is not None: mask &= hi.le(age_max)
    return mask


def population(raw, profiles, role, season, metrics, *, peer_leagues=None,
               peer_age_min=None, peer_age_max=None, peer_minutes=900, min_peers=10):
    """Compute exact-role rates and numeric midranks against explicit peers.

    Benchmark selection is independent of display filters. All competition
    profiles are retained; the same player can have several competition rows.
    """
    if peer_minutes < 1 or min_peers < 1: raise ValueError('Invalid benchmark size')
    if peer_age_min is not None and peer_age_max is not None and peer_age_min > peer_age_max:
        raise ValueError('Invalid benchmark age interval')
    metrics = list(dict.fromkeys(metrics))
    if not metrics or any(m not in METRICS or (METRICS[m][0]=='goalkeeping' and role!='Goalkeeper') for m in metrics):
        raise ValueError('Invalid metric for selected role')
    src = scope_raw(raw, role, season)
    if profiles.duplicated(RKEY).any(): raise ValueError('Duplicate catalogue keys')
    meta = profiles.loc[profiles[ROLE].eq(role)&profiles.season.astype(str).eq(str(season))].copy()
    columns = list(dict.fromkeys(RKEY + ['player','profile_last_team','season_start','age_accepted','age_estimated_lower','age_estimated_upper','ml_ready','recruitment_excluded','archetype']))
    meta = meta.reindex(columns=columns)
    stats = pd.DataFrame(index=src.index)
    stats['minutes'] = numeric(src,'minutes')
    for m in metrics: stats[m] = metric_values(src,m)
    frame = stats.reset_index().merge(meta,on=RKEY,how='left',validate='one_to_one',indicator=True)
    if not frame['_merge'].eq('both').all():
        raise ValueError('Recorded-position catalogue is incomplete for this cohort; reload verified artifacts.')
    frame = frame.drop(columns='_merge')
    peer = frame.minutes.ge(peer_minutes)
    if peer_leagues is not None: peer &= frame.comp.isin(peer_leagues)
    if peer_age_min is not None or peer_age_max is not None: peer &= age_mask(frame,peer_age_min,peer_age_max)
    counts = {}
    for m in metrics:
        frame['pct__'+m], counts[m] = midrank(frame[m],frame.loc[peer,m],min_peers)
    return frame, {'benchmark_profiles':int(peer.sum()),'peer_counts':counts}


def filter_population(frame, *, leagues=None, min_minutes=900, age_min=None, age_max=None, exclude_ended=False):
    if min_minutes < 1: raise ValueError('Invalid candidate minutes')
    if age_min is not None and age_max is not None and age_min > age_max: raise ValueError('Invalid candidate age interval')
    mask = frame.minutes.ge(min_minutes)
    if leagues is not None: mask &= frame.comp.isin(leagues)
    if age_min is not None or age_max is not None: mask &= age_mask(frame,age_min,age_max)
    if exclude_ended and 'recruitment_excluded' in frame: mask &= ~frame.recruitment_excluded.eq(True).fillna(False)
    return frame.loc[mask].copy()


def full_report(frame, key, metrics, audit):
    mask = np.ones(len(frame),dtype=bool)
    for c,v in zip(RKEY,key): mask &= frame[c].astype(str).eq(str(v)).to_numpy()
    if len(key)!=len(RKEY) or mask.sum()!=1: raise ValueError('Exact report profile not available')
    row=frame.loc[mask].iloc[0]
    return pd.DataFrame([{'Feature ID':m,'Category':METRICS[m][0], 'Value':row[m], 'Percentile':row['pct__'+m], 'Benchmark n':audit['peer_counts'][m], 'Direction':METRICS[m][1]} for m in metrics])


def scatter_data(frame, x, y, *, percentile=False, size=None):
    if x==y: raise ValueError('Select different axes')
    xc,yc = ('pct__'+x,'pct__'+y) if percentile else (x,y)
    result=frame.loc[numeric(frame,xc).notna() & numeric(frame,yc).notna()].copy()
    result['chart_x']=numeric(result,xc); result['chart_y']=numeric(result,yc)
    if size:
        # A bubble area must be finite and nonnegative. Never map missing to zero.
        s=numeric(result,size); result=result.loc[s.notna()&s.ge(0)].copy()
        result['chart_size']=s.loc[result.index]
    return result


def scatter_figure(data, *, x_label, y_label, color='comp', bubble=False, median=True, highlights=(), percentile=False):
    import plotly.express as px
    import plotly.graph_objects as go
    data=data.copy()
    data['Player label']=data['player'].fillna('Unknown').astype(str)+' · '+data['profile_last_team'].fillna('Unknown club').astype(str)
    fig=px.scatter(data,x='chart_x',y='chart_y',color=color if color in data else None,
                   size='chart_size' if bubble and not data.empty and data.chart_size.max()>0 else None,
                   size_max=18,hover_name='Player label',hover_data={'minutes':True,'player_id':True,'chart_x':':.3f','chart_y':':.3f'},
                   labels={'chart_x':x_label,'chart_y':y_label,'comp':'Competition','competition_label':'Competition','archetype':'Archetype'},template='plotly_dark')
    fig.update_traces(marker=dict(opacity=.65))
    if median and not data.empty:
        fig.add_vline(x=float(data.chart_x.median()),line_dash='dash',line_color='#a0a0a0')
        fig.add_hline(y=float(data.chart_y.median()),line_dash='dash',line_color='#a0a0a0')
    if highlights:
        keys={tuple(str(v) for v in k) for k in highlights}
        selected=data.loc[data[RKEY].astype(str).apply(tuple,axis=1).isin(keys)]
        if not selected.empty:
            fig.add_trace(go.Scatter(x=selected.chart_x,y=selected.chart_y,mode='markers+text',text=selected.player,textposition='top center',name='Highlighted',marker=dict(size=14,color='#35d5ad',line=dict(color='white',width=1.5)),hovertext=selected['Player label']))
    if percentile: fig.update_xaxes(range=[-2,102]); fig.update_yaxes(range=[-2,102])
    fig.update_layout(height=570,legend=dict(orientation='h'),margin=dict(l=20,r=20,t=30,b=40))
    return fig


def pizza_figure(table):
    import plotly.graph_objects as go
    # Missing percentiles are excluded, never represented as zero.
    t=table.dropna(subset=['Percentile'])
    colors=['#0d9488' if v>=75 else '#457b9d' if v>=25 else '#b77938' for v in t.Percentile]
    fig=go.Figure(go.Barpolar(r=t.Percentile,theta=t.Feature,marker_color=colors,hovertemplate='%{theta}: %{r:.1f}<extra></extra>'))
    fig.update_layout(template='plotly_dark',height=490,polar=dict(radialaxis=dict(range=[0,100],tickvals=[25,50,75,100])),margin=dict(l=90,r=90,t=40,b=40))
    return fig
