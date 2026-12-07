"""Read-only career evidence using existing exact positional and usage artifacts."""
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY, ROLE
from src.scoutiq_criteria_search import METRICS, numeric, metric_values, midrank, scope_raw
from src.scoutiq_nine_role_app_support import SCOUTING_METRICS_BY_ROLE, age_label, sample_label

UNCLASSIFIED = 'Unclassified substitute'


def _player_rows(frame, player_id):
    return frame.loc[frame.player_id.astype(str).eq(str(player_id))].copy()


def _season_start(season):
    s = str(season)
    if len(s) != 4 or not s.isdigit() or (int(s[:2])+1)%100 != int(s[2:]):
        raise ValueError(f'Unrecognized season code: {s}')
    return 2000+int(s[:2])


def _identity(frame):
    if not set(RKEY) <= set(frame):
        raise ValueError('Missing four-part profile identity')
    if frame[RKEY].isna().any().any():
        raise ValueError('Missing profile identity')
    f = frame.copy()
    for c in RKEY:
        f[c] = f[c].astype(str)
    if f.duplicated(RKEY).any():
        raise ValueError('Duplicate four-part profile identity')
    return f


def career_evidence(profiles, usage, player_id):
    """One timeline row per competition-season, with all recorded minute buckets.

    Club labels are the union of available *last observed role clubs*, not a
    transfer history. Unknown-only seasons remain visible. Usage is authoritative
    for minute totals; a missing or mismatched mapped profile is not silently used.
    """
    if usage is None or 'minutes' not in usage or 'minutes' not in profiles:
        raise ValueError('Career history requires the recorded-position usage and catalogue sources')
    p = _identity(_player_rows(profiles, player_id))
    u = _identity(_player_rows(usage, player_id))
    if u.empty:
        if not p.empty: raise ValueError('No usage buckets for selected player; check local artifacts')
        return pd.DataFrame(), pd.DataFrame(), p
    u['minutes'] = numeric(u,'minutes')
    if u.minutes.isna().any() or u.minutes.lt(0).any():
        raise ValueError('Invalid recorded positional minutes')
    u = u.loc[u.minutes.gt(0)].copy()
    u[ROLE] = u[ROLE].replace({'Wide midfielder':'Winger','__UNMAPPED__':UNCLASSIFIED,'Unknown':UNCLASSIFIED})
    if not u[ROLE].isin([*SCOUTING_METRICS_BY_ROLE,UNCLASSIFIED]).all():
        raise ValueError('Unexpected recorded position in usage source')
    u = u.groupby(RKEY,as_index=False,sort=False).minutes.sum()
    p = p.loc[numeric(p,'minutes').gt(0)].copy()
    p['minutes'] = numeric(p,'minutes')
    mapped = u.loc[u[ROLE].ne(UNCLASSIFIED)]
    check = mapped.merge(p[RKEY+['minutes']],on=RKEY,how='outer',suffixes=('_usage','_catalogue'),indicator=True,validate='one_to_one')
    if check['_merge'].eq('right_only').any() or not np.isclose(check.loc[check['_merge'].eq('both'),'minutes_usage'],check.loc[check['_merge'].eq('both'),'minutes_catalogue'],rtol=0,atol=1e-6).all():
        raise ValueError('Catalogue and recorded-position usage disagree; verify local artifacts')
    u['season_start'] = u.season.map(_season_start)
    p['season_start'] = p.season.map(_season_start)
    rows = []
    for (comp,season), group in u.groupby(['comp','season'],sort=False):
        meta = p.loc[p.comp.eq(comp)&p.season.eq(season)]
        total = group.minutes.sum()
        known = group.loc[group[ROLE].ne(UNCLASSIFIED)].sort_values(['minutes',ROLE],ascending=[False,True])
        unknown = group.loc[group[ROLE].eq(UNCLASSIFIED),'minutes'].sum()
        top = 'Unclassified only' if known.empty else ' / '.join(known.loc[known.minutes.eq(known.minutes.max()),ROLE])
        clubs = sorted({str(v) for v in meta.get('profile_last_team',[]) if pd.notna(v) and str(v).strip() and str(v)!='Unknown recorded club'})
        ages = sorted(set(meta.apply(age_label,axis=1))) if not meta.empty else []
        ages = [a for a in ages if a!='Unknown']
        rows.append(dict(comp=comp,season=season,season_start=_season_start(season),minutes=total,
                         mapped_minutes=total-unknown,unclassified_minutes=unknown,dominant_role=top,
                         last_role_clubs='; '.join(clubs) or 'Unknown',age='; '.join(ages) or 'Unknown',
                         catalogue_missing_roles=len(known)-len(meta)))
    if not rows: return pd.DataFrame(),u,p
    timeline=pd.DataFrame(rows).sort_values(['season_start','comp']).reset_index(drop=True)
    if timeline.empty: return timeline,u,p
    u=u.merge(timeline[['comp','season','minutes']].rename(columns={'minutes':'total_minutes'}),on=['comp','season'],validate='many_to_one')
    u['share_pct']=100*u.minutes/u.total_minutes
    return timeline,u.sort_values(['season_start','comp',ROLE]).reset_index(drop=True),p.sort_values(['season_start','comp',ROLE]).reset_index(drop=True)


def historical_metrics(raw, player_id, role, metrics, *, min_minutes=1, peer_minutes=900, min_peers=10):
    """Same-role, separate competition-season profiles; numeric percentiles against
    each season's all-covered-league peer cohort. Candidate filters never alter peers.
    """
    if raw is None or not isinstance(raw.index,pd.MultiIndex) or list(raw.index.names)!=RKEY or not raw.index.is_unique:
        raise ValueError('Unique exact four-part raw data required')
    metrics=list(dict.fromkeys(metrics))
    if role not in SCOUTING_METRICS_BY_ROLE or not metrics or any(m not in METRICS or (METRICS[m][0]=='goalkeeping' and role!='Goalkeeper') for m in metrics):
        raise ValueError('Invalid role or metric selection')
    if min_minutes<1 or peer_minutes<1 or min_peers<1: raise ValueError('Invalid minutes or peer threshold')
    mask=(raw.index.get_level_values('player_id').astype(str)==str(player_id)) & (raw.index.get_level_values(ROLE)==role)
    own=raw.loc[mask & numeric(raw,'minutes').ge(min_minutes).to_numpy()]
    results=[]
    for season in sorted(set(own.index.get_level_values('season').astype(str)),key=_season_start):
        cohort=scope_raw(raw,role,season)
        target=cohort.loc[(cohort.index.get_level_values('player_id').astype(str)==str(player_id)) & numeric(cohort,'minutes').ge(min_minutes).to_numpy()]
        peers=numeric(cohort,'minutes').ge(peer_minutes)
        part=pd.DataFrame(index=target.index)
        part['minutes']=numeric(target,'minutes')
        for m in metrics:
            part[m]=metric_values(target,m)
            part['pct__'+m],n=midrank(part[m],metric_values(cohort,m).loc[peers],min_peers)
            part['n__'+m]=n
        results.append(part.reset_index())
    columns=RKEY+['minutes']+[c for m in metrics for c in (m,'pct__'+m,'n__'+m)]
    if not results: return pd.DataFrame(columns=columns+['season_start','sample'])
    result=pd.concat(results,ignore_index=True)[columns]
    result['season_start']=result.season.map(_season_start)
    result['sample']=result.minutes.map(sample_label)
    return result.sort_values(['season_start','comp']).reset_index(drop=True)


def compare_periods(history, earlier, later, metrics):
    """Signed numeric change between two exact same-role rows; missing stays missing."""
    def lookup(key):
        if len(key)!=len(RKEY): raise ValueError('Exact profile key required')
        mask=history[RKEY].astype(str).eq(pd.Series(dict(zip(RKEY,map(str,key))))).all(axis=1)
        if mask.sum()!=1: raise ValueError('Historical profile unavailable or ambiguous')
        return history.loc[mask].iloc[0]
    a,b=lookup(earlier),lookup(later)
    if str(a.player_id)!=str(b.player_id) or a[ROLE]!=b[ROLE] or a.season_start>=b.season_start:
        raise ValueError('Select two different seasons for the same player and role, earlier first')
    rows=[]
    for m in metrics:
        rows.append({'Metric':m,'Earlier value':a[m],'Later value':b[m],'Raw change':b[m]-a[m],
                     'Earlier percentile':a['pct__'+m],'Later percentile':b['pct__'+m],
                     'Percentile change (pp)':b['pct__'+m]-a['pct__'+m],
                     'Earlier peers':a['n__'+m],'Later peers':b['n__'+m]})
    return pd.DataFrame(rows)


def trend_figure(history, metric, *, percentile=False, label=None):
    import plotly.graph_objects as go
    from src.scoutiq_nine_role_app_support import league_label, season_label
    fig=go.Figure()
    col='pct__'+metric if percentile else metric
    if history.empty: return fig
    years=list(range(int(history.season_start.min()),int(history.season_start.max())+1))
    for comp,group in history.groupby('comp',sort=True):
        # A separate line per competition; missing seasons are explicit gaps.
        g=group.set_index('season_start').reindex(years)
        fig.add_trace(go.Scatter(x=years,y=g[col],mode='lines+markers',connectgaps=False,name=league_label(comp),
                      customdata=g[['minutes','n__'+metric]].to_numpy(),
                      hovertemplate='%{y:.2f}<br>Minutes: %{customdata[0]:,.0f}<br>Finite benchmark peers: %{customdata[1]:,.0f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark',height=390,margin=dict(l=20,r=20,t=20,b=40),legend=dict(orientation='h'),yaxis_title=label or metric)
    fig.update_xaxes(tickmode='array',tickvals=years,ticktext=[season_label(y) for y in years])
    if percentile: fig.update_yaxes(range=[0,100])
    return fig


# A consistent metric palette across both charts. Competition is encoded by
# dash/marker, not by color, so a metric retains its color after a transfer.
TREND_COLORS = ('#2DD4BF', '#60A5FA', '#FBBF24', '#F472B6', '#A78BFA', '#FB923C')
TREND_DASHES = ('solid', 'dash', 'dot', 'dashdot', 'longdash')
TREND_MARKERS = ('circle', 'square', 'diamond', 'triangle-up', 'cross')


def _raw_unit(metric):
    if metric.endswith('_pct_benchmark'):
        return 'Percentage (%)'
    if metric.endswith('_p90'):
        return 'Per 90 minutes'
    if METRICS[metric][0] == 'season totals':
        return 'Season total'
    raise ValueError(f'Unrecognized raw metric unit: {metric}')


def multi_trend_figure(history, metrics, *, percentile=False, labels=None, separate_scales=False):
    """Plot all selected metrics without mixing units or changing the evidence.

    Percentiles always share one 0–100 axis. Raw metrics share axes by unit,
    or get one independently scaled panel per metric when requested. A metric's
    color and legend group are consistent across competitions and both charts.
    Missing seasons/values remain gaps; different competitions are never joined.
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    from src.scoutiq_nine_role_app_support import league_label, season_label

    metrics = list(dict.fromkeys(metrics))
    if not 1 <= len(metrics) <= 6 or any(m not in METRICS for m in metrics):
        raise ValueError('Select one to six registered development metrics')
    labels = labels or {}
    if history.empty:
        return go.Figure()
    columns = ['comp', 'season_start', 'minutes'] + [c for m in metrics for c in (('pct__'+m if percentile else m), 'n__'+m)]
    if not set(columns) <= set(history.columns):
        raise ValueError('Missing historical chart evidence')
    if history.duplicated(['comp', 'season_start']).any():
        raise ValueError('Ambiguous competition-season chart evidence')
    if percentile:
        panels = {'Numeric percentile': metrics}
    elif separate_scales:
        panels = {m: [m] for m in metrics}
    else:
        panels = {}
        for m in metrics:
            panels.setdefault(_raw_unit(m), []).append(m)
    n = len(panels)
    fig = make_subplots(rows=n, cols=1, shared_xaxes=True, vertical_spacing=min(.08, .25/max(n-1, 1)))
    years = list(range(int(history.season_start.min()), int(history.season_start.max())+1))
    competitions = [(comp, group.set_index('season_start').reindex(years)) for comp, group in history.groupby('comp', sort=True)]
    for row, (panel, members) in enumerate(panels.items(), 1):
        for m in members:
            i = metrics.index(m)
            col = 'pct__'+m if percentile else m
            label = labels.get(m, m)
            for j, (comp, g) in enumerate(competitions):
                league = league_label(comp)
                name = label if len(competitions) == 1 else f'{label} · {league}'
                # Keep numeric hover values numeric; a mixed NumPy string array
                # would prevent Plotly's numeric formatting from working.
                custom = [[season_label(y), mins, peers] for y, mins, peers in zip(years, g['minutes'], g['n__'+m])]
                fig.add_trace(go.Scatter(
                    x=years, y=g[col], mode='lines+markers', connectgaps=False,
                    name=name, legendgroup=m, legendrank=i*10+j,
                    line=dict(color=TREND_COLORS[i], dash=TREND_DASHES[j%len(TREND_DASHES)], width=2.5),
                    marker=dict(symbol=TREND_MARKERS[j%len(TREND_MARKERS)], size=7),
                    customdata=custom,
                    hovertemplate='Season: %{customdata[0]}<br>Value: %{y:.2f}<br>Minutes: %{customdata[1]:,.0f}<br>Finite benchmark peers: %{customdata[2]:,.0f}<extra>%{fullData.name}</extra>'
                ), row=row, col=1)
        title = labels.get(panel, panel) if not percentile and separate_scales else panel
        if not percentile and separate_scales:
            title = f'{title} ({_raw_unit(members[0])})' if title == members[0] else title
        fig.update_yaxes(title_text=title, row=row, col=1)
        if percentile or (not percentile and _raw_unit(members[0]) == 'Percentage (%)'):
            fig.update_yaxes(range=[0,100], row=row, col=1)
        fig.update_xaxes(tickmode='array', tickvals=years, ticktext=[season_label(y) for y in years], row=row, col=1)
    fig.update_layout(template='plotly_dark', height=420 if n==1 else 270*n+110,
                      margin=dict(l=25,r=25,t=20,b=30),
                      legend=dict(orientation='h', yanchor='top', y=-.13 if n==1 else -.05,
                                  groupclick='togglegroup', traceorder='grouped'), hovermode='closest')
    return fig
