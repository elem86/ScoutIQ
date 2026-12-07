"""Read-only group comparison: exact identities, aligned metrics, no model changes."""
import numpy as np
import pandas as pd

GROUP_REQUEST = '_scoutiq_group_compare_request'
GROUP_SELECTION = '_scoutiq_group_compare_selection'
MODE_KEY = '_scoutiq_comparison_mode'
PAIR_MODE = 'Two-player comparison'
GROUP_MODE = 'Advanced multi-player comparison'
COLS = ['Feature ID', 'Feature', 'Source feature value', 'Percentile', 'Benchmark n', 'Interpretation']


def validate_group(keys):
    keys = tuple(tuple(k) for k in keys)
    if not 2 <= len(keys) <= 5 or any(len(k) != 4 for k in keys):
        raise ValueError('Choose two to five exact recorded profiles.')
    if len(set(keys)) != len(keys):
        raise ValueError('Choose distinct recorded profiles.')
    if len({k[3] for k in keys}) != 1:
        raise ValueError('All profiles must share the same recorded position.')
    return keys


def request_group_comparison(state, keys):
    from src.scoutiq_nine_role_navigation import REQUEST_KEY
    from src.scoutiq_watchlist_navigation import COMPARE_PAIR
    state[GROUP_REQUEST] = validate_group(keys)
    state.pop(COMPARE_PAIR, None)
    state.pop('_scoutiq_pair_compare_requested', None)
    state[REQUEST_KEY] = 'Player comparison'


def consume_comparison_request(state, pair_key):
    """Called before constructing the mode widget. Pair routing stays backward-compatible."""
    pending = state.pop(GROUP_REQUEST, None)
    if pending is not None:
        state[GROUP_SELECTION] = validate_group(pending)
        state.pop(pair_key, None)
        state[MODE_KEY] = GROUP_MODE
    elif state.get('_scoutiq_pair_compare_requested', False):
        state.pop('_scoutiq_pair_compare_requested', None)
        state.pop(GROUP_SELECTION, None)
        state[MODE_KEY] = PAIR_MODE


def finite(series, *, percentile=False):
    s = pd.to_numeric(series, errors='coerce').astype(float)
    s = s.where(np.isfinite(s))
    return s.where(s.between(0, 100)) if percentile else s


def unique_names(rows):
    names = [str(r['player']) for r in rows]
    return [n if names.count(n) == 1 else f"{n} · {r['season']} · {r['comp']} · ID {r['player_id']}" for n, r in zip(names, rows)]


def aligned_metrics(tables, selected=None):
    """Union of metric IDs in source order; align by ID, never row position."""
    ids = list(dict.fromkeys(m for table in tables for m in table['Feature ID']))
    if selected is not None:
        selected = set(selected)
        ids = [m for m in ids if m in selected]
    labels, directions = {}, {}
    indexed = []
    for table in tables:
        t = table.reindex(columns=COLS).set_index('Feature ID', verify_integrity=True)
        for metric, row in t.iterrows():
            if pd.notna(row.Feature): labels.setdefault(metric, row.Feature)
            if pd.notna(row.Interpretation): directions.setdefault(metric, row.Interpretation)
        indexed.append(t)
    out = []
    for t in indexed:
        t = t.reindex(ids).copy()
        t['Feature'] = [labels.get(m, m) for m in ids]
        t['Interpretation'] = [directions.get(m, '') for m in ids]
        t['Percentile'] = finite(t['Percentile'], percentile=True)
        t['Source feature value'] = finite(t['Source feature value'])
        t['Benchmark n'] = finite(t['Benchmark n'])
        out.append(t.reset_index())
    return out


def shared_tables(tables):
    aligned = aligned_metrics(tables)
    if not aligned: return []
    mask = np.logical_and.reduce([t['Percentile'].notna().to_numpy() for t in aligned])
    return [t.loc[mask].reset_index(drop=True) for t in aligned]


def wide_table(tables, names):
    aligned = aligned_metrics(tables)
    if not aligned: return pd.DataFrame()
    out = aligned[0][['Feature', 'Interpretation']].copy()
    for t, name in zip(aligned, names):
        out[name+' · value'] = t['Source feature value']
        out[name+' · percentile'] = t['Percentile']
        out[name+' · peer n'] = t['Benchmark n']
    return out


def differences(tables, names, reference=0, minimum_gap=15, limit=3):
    """Descriptive percentile gaps only; never treat higher as universally better."""
    aligned = aligned_metrics(tables)
    result = []
    for i, t in enumerate(aligned):
        if i == reference: continue
        a = aligned[reference]
        valid = (a['Percentile'].notna() & t['Percentile'].notna() &
                 a['Source feature value'].notna() & t['Source feature value'].notna() &
                 a['Benchmark n'].ge(10) & t['Benchmark n'].ge(10))
        gap = (t['Percentile'] - a['Percentile']).where(valid)
        for idx in gap.abs().loc[lambda s:s.ge(minimum_gap)].sort_values(ascending=False, kind='stable').head(limit).index:
            result.append({'Profile':names[i], 'Reference':names[reference], 'Metric':t.loc[idx,'Feature'],
                           'Reference percentile':float(a.loc[idx,'Percentile']),
                           'Profile percentile':float(t.loc[idx,'Percentile']),
                           'Gap (percentage points)':float(gap.loc[idx])})
    return pd.DataFrame(result, columns=['Profile','Reference','Metric','Reference percentile','Profile percentile','Gap (percentage points)'])


def league_raw(raw, competition):
    if raw is None: return None
    return raw.loc[raw.index.get_level_values('comp').astype(str) == str(competition)]

COLORS = ['#35D5AD','#F3AF65','#6399EB','#D681D8','#E5D864']


def group_radar(tables, names):
    import plotly.graph_objects as go
    fig = go.Figure()
    for t, name, color in zip(tables,names,COLORS):
        labels, vals = t.Feature.tolist(), t.Percentile.tolist()
        if not labels: continue
        fig.add_trace(go.Scatterpolar(theta=labels+[labels[0]],r=vals+[vals[0]],name=name,mode='lines+markers',line=dict(color=color,width=2),hovertemplate='%{theta}: %{r:.1f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark',polar=dict(radialaxis=dict(range=[0,100],tickvals=[25,50,75,100])),height=550,margin=dict(l=100,r=100,t=70,b=65),legend=dict(orientation='h',y=1.12))
    return fig


def group_bars(tables, names):
    import plotly.graph_objects as go
    fig = go.Figure()
    for t,name,color in zip(tables,names,COLORS):
        fig.add_trace(go.Bar(x=t.Percentile,y=t.Feature,name=name,orientation='h',marker_color=color,hovertemplate='%{y}: %{x:.1f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark',barmode='group',height=max(340,len(tables[0])*max(55,16*len(tables))+100),legend=dict(orientation='h',y=1.05),xaxis=dict(range=[0,100],title='Numeric percentile (0–100)'),yaxis=dict(autorange='reversed',automargin=True))
    return fig
