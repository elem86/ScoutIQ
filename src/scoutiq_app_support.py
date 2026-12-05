"""Presentation helpers for the local ScoutIQ UI. No IO or model changes."""
import pandas as pd
from src.scoutiq_similarity import distances


def season_label(start):
    start = int(start)
    return f'{start}/{str(start + 1)[-2:]}'


def age_label(row):
    exact, lo, hi = (row.get(k) for k in ('age_accepted', 'age_estimated_lower', 'age_estimated_upper'))
    if pd.notna(exact):
        return f'{float(exact):g} (accepted)'
    if pd.notna(lo) and pd.notna(hi) and lo <= hi:
        return f'{float(lo):g}–{float(hi):g} (estimated)'
    return 'Unknown'


def profile_key(row):
    return (str(row['comp']), str(row['season']), row['player_id'])


def profile_label(row):
    return (f"{row['player']} | {row['profile_last_team']} | "
            f"{league_label(row['comp'])} | {season_label(row['season_start'])} | "
            f"{row['primary_position']} | ID {row['player_id']}")


def discover(profiles, name='', roles=None, seasons=None, leagues=None, min_minutes=450):
    """Explorer filters, not recruitment eligibility; no deduplication."""
    p = profiles
    if name.strip():
        p = p.loc[p.player.astype('string').str.contains(name.strip(), case=False, regex=False, na=False)]
    for col, values in [('primary_position', roles), ('season_start', seasons), ('comp', leagues)]:
        if values is not None:
            p = p.loc[p[col].isin(values)]
    p = p.loc[p.minutes.ge(min_minutes)].copy()
    return p.sort_values(['season_start', 'minutes', 'player', 'comp', 'player_id'],
                         ascending=[False, False, True, True, True], kind='stable')


def compare_profiles(engine, left_key, right_key):
    a, b = engine.reference(*left_key), engine.reference(*right_key)
    if a.primary_position != b.primary_position:
        raise ValueError('Compare profiles within the same positional feature space.')
    cols = engine.features(a.primary_position)
    table = pd.DataFrame({'Feature': [c.removeprefix('z__') for c in cols],
                          'Reference z': [float(a[c]) for c in cols],
                          'Comparison z': [float(b[c]) for c in cols]})
    table['Absolute gap'] = (table['Reference z'] - table['Comparison z']).abs()
    return table, float(distances(a, b.to_frame().T, cols)[0])


def display_table(frame):
    """Whitelist player metadata, never expose internal standardized columns by default."""
    labels = {'rank':'Rank', 'player':'Player', 'profile_last_team':'Last observed club',
              'comp':'Competition', 'primary_position':'Position', 'minutes':'Minutes',
              'archetype':'Archetype', 'distance':'RMS distance', 'career_status':'Career status',
              'assignment_warning':'Assignment warning', 'role_shift_warning':'Role shift warning',
              'closest_features':'Closest features', 'largest_gaps':'Largest gaps',
              'same_archetype':'Same archetype'}
    out = frame[[c for c in labels if c in frame]].rename(columns=labels).copy()
    if 'season_start' in frame:
        out.insert(min(4, len(out.columns)), 'Season', frame.season_start.map(season_label))
    if 'age_accepted' in frame:
        out['Season-start age'] = frame.apply(age_label, axis=1)
    if 'Competition' in out:
        out['Competition'] = out['Competition'].map(league_label)
    for col in ('Closest features', 'Largest gaps'):
        if col in out:
            out[col] = out[col].map(lambda x: '; '.join(feature_label(y.strip()) for y in x.split(';')) if isinstance(x,str) and x else x)
    if 'RMS distance' in out:
        out['RMS distance'] = out['RMS distance'].round(4)
    return out


LEAGUES = {'eng':'Premier League', 'esp':'La Liga', 'ita':'Serie A',
           'ger':'Bundesliga', 'fra':'Ligue 1'}


def league_label(code):
    return LEAGUES.get(str(code), str(code))


def feature_label(feature):
    """Display-only labels; registry identifiers remain unchanged."""
    f = str(feature).removeprefix('z__')
    overrides = {'npxg_p90':'Non-penalty xG / 90', 'xa_p90':'xA / 90',
                 'xg_p90':'xG / 90', 'dispossessed_p90':'Dispossessions / 90'}
    if f in overrides:
        return overrides[f]
    return (f.removesuffix('_benchmark').replace('_p90', ' / 90')
            .replace('_pct', ' (%)').replace('_', ' ').capitalize()
            + (' (benchmark)' if f.endswith('_benchmark') else ''))


def percentile_profile(engine, row, min_minutes=900):
    """Midrank empirical percentile of standardized values, not an ability grade.

    Same positional group and season, all covered competitions, profiles >=900 min.
    The cohort may include the reference. No deduplication across competitions.
    """
    import numpy as np
    cohort = engine.role_table(row.primary_position)
    cohort = cohort.loc[cohort.season_start.eq(row.season_start) & cohort.minutes.ge(min_minutes)]
    rows = []
    for c in engine.features(row.primary_position):
        x = float(row[c]); values = cohort[c].to_numpy(dtype=float)
        p = 100 * ((values < x).sum() + .5 * (values == x).sum()) / len(values) if len(values) else np.nan
        rows.append({'Feature ID':c.removeprefix('z__'), 'Feature':feature_label(c),
                     'Standardized value':x, 'Percentile':p})
    return pd.DataFrame(rows), len(cohort)


def raw_values(raw, row, features):
    """Exact feature names and exact profile key only; never substitute a proxy."""
    if raw is None:
        return [float('nan')] * len(features)
    key = profile_key(row)
    try:
        record = raw.loc[key]
    except KeyError:
        return [float('nan')] * len(features)
    if isinstance(record, pd.DataFrame):
        raise ValueError('Duplicate raw profile key')
    return [pd.to_numeric(record.get(f, float('nan')), errors='coerce') for f in features]


def portrait_for(folder, player_id):
    """Only locally approved, attributed files. No network calls or name guesses."""
    from pathlib import Path
    root = Path(folder).resolve()
    manifest = root / 'portraits.csv'
    if not manifest.is_file():
        return None
    try:
        m = pd.read_csv(manifest, dtype=str, keep_default_na=False)
        required = {'player_id','file','source_url','author','license','approved'}
        if not required <= set(m):
            return None
        matches = m.loc[m.player_id.eq(str(player_id))]
        if len(matches) != 1:
            return None
        r = matches.iloc[0]
        if r.approved.strip().lower() != 'true' or not all(r[x].strip() for x in required):
            return None
        if not r.source_url.startswith(('https://','http://')):
            return None
        p = (root / r.file).resolve()
        if not p.is_relative_to(root) or p.suffix.lower() not in {'.png','.jpg','.jpeg','.webp'} or not p.is_file():
            return None
        return p, f'{r.author} · {r.license} · {r.source_url}'
    except (OSError, ValueError, pd.errors.ParserError):
        return None


PLAYER_COLORS = ('#35D5AD', '#F3AF65')


def comparison_names(a, b):
    """Unambiguous display labels for two distinct historical profiles."""
    names = [str(a.player), str(b.player)]
    if names[0] == names[1] or a.player_id == b.player_id:
        names = [f'{r.player} · {season_label(r.season_start)} · {league_label(r.comp)}' for r in (a,b)]
    if names[0] == names[1]:
        names = [f'{n} · ID {r.player_id}' for n,r in zip(names,(a,b))]
    return names


def metric_direction(feature):
    """Conservative display guidance, never modifies numeric percentile or RMS."""
    f = str(feature).removeprefix('z__').removesuffix('_benchmark')
    if f in {'dispossessed_p90','dispossessions_p90','errors_leading_to_shot_p90',
             'errors_leading_to_shots_p90','errors_leading_to_goal_p90','errors_leading_to_goals_p90',
             'miscontrols_p90','dribbled_past_p90'}:
        return 'Lower usually preferable'
    return 'Context-dependent'


def radar_figure(tables, names):
    import plotly.graph_objects as go
    fig = go.Figure()
    for t, name, color in zip(tables, names, PLAYER_COLORS):
        labels = t.Feature.tolist(); vals = t.Percentile.tolist()
        if not labels or t.Percentile.isna().any():
            continue
        fill = 'rgba(53,213,173,0.20)' if color == PLAYER_COLORS[0] else 'rgba(243,175,101,0.18)'
        fig.add_trace(go.Scatterpolar(r=vals+[vals[0]], theta=labels+[labels[0]], name=name,
                      fill='toself', fillcolor=fill, line=dict(color=color, width=2.5),
                      mode='lines+markers', marker=dict(size=5),
                      hovertemplate='%{theta}: %{r:.1f} percentile<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                      polar=dict(bgcolor='#15242B', angularaxis=dict(tickfont=dict(size=12),gridcolor='#354952',linecolor='#48616B'),
                                 radialaxis=dict(range=[0,100],tickvals=[25,50,75,100],tickfont=dict(size=10),gridcolor='#354952',linecolor='#48616B')),
                      font=dict(color='#E6F1F2'), margin=dict(l=100,r=100,t=65,b=65),height=470,
                      legend=dict(orientation='h', y=1.13, x=0.5,xanchor='center'))
    return fig


def horizontal_figure(labels, series, *, axis_title, percentile=False):
    """Side-by-side horizontal bars; missing values are not replaced with zero."""
    import plotly.graph_objects as go
    labels = list(labels)
    fig = go.Figure()
    for (name, values), color in zip(series, PLAYER_COLORS):
        fig.add_trace(go.Bar(x=list(values), y=labels, orientation='h',name=name,marker_color=color,
                             hovertemplate='%{y}: %{x:.2f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark', barmode='group', paper_bgcolor='rgba(0,0,0,0)',
                      plot_bgcolor='rgba(0,0,0,0)', font=dict(color='#E6F1F2',size=12),
                      height=max(330, 48*len(labels)+100),margin=dict(l=10,r=20,t=55,b=40),
                      legend=dict(orientation='h',y=1.13,x=0),
                      xaxis=dict(title=axis_title,gridcolor='#354952',zerolinecolor='#78919B',
                                 **({'range':[0,100]} if percentile else {})),
                      yaxis=dict(autorange='reversed',automargin=True))
    return fig
