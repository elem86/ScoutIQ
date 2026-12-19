"""Read-only PCA views of the existing ScoutIQ positional models.

No model fitting, cluster prediction, or modification of the release index.
"""
import re
import numpy as np
import pandas as pd

ROLE = 'position_group_observed'
KEY = ['comp', 'season', 'player_id', ROLE]
PC_PATTERN = re.compile(r'pc_\d{2,}$')
SPLITS = ('train', 'holdout', 'emerging')


def profile_key(row):
    return (str(row['comp']), str(row['season']), int(row['player_id']), str(row[ROLE]))


def components(frame):
    """Only finite, populated saved components for the selected role."""
    return sorted((c for c in frame if PC_PATTERN.fullmatch(str(c)) and
                   np.isfinite(pd.to_numeric(frame[c], errors='coerce').to_numpy(dtype=float, na_value=np.nan)).any()),
                  key=lambda c: int(c.split('_')[1]))


def validate_role(frame, role):
    needed = set(KEY + ['split', 'minutes', 'cluster_id', 'archetype', 'player', 'season_start', 'profile_last_team'])
    if not needed <= set(frame):
        raise ValueError('PCA index is missing required profile metadata.')
    if frame.empty or not frame[ROLE].eq(role).all() or frame[KEY].isna().any().any() or frame.duplicated(KEY).any():
        raise ValueError('Invalid or duplicate exact positional profiles.')
    if not frame.split.isin(SPLITS).all() or frame.cluster_id.isna().any():
        raise ValueError('Missing or unrecognized saved model assignments.')
    pcs = components(frame)
    if len(pcs) < 2:
        raise ValueError('Fewer than two saved PCA components are available for this role.')
    return pcs


def number(frame, col):
    if col not in frame:
        return pd.Series(np.nan, index=frame.index)
    return pd.to_numeric(frame[col], errors='coerce').replace([np.inf, -np.inf], np.nan)


def filter_profiles(frame, *, seasons=None, leagues=None, min_minutes=450, splits=None,
                    clusters=None, max_age=None, exclude_ended=False):
    if min_minutes < 1:
        raise ValueError('Minimum minutes must be positive.')
    mask = number(frame, 'minutes').ge(min_minutes)
    for col, selected in [('season', seasons), ('comp', leagues), ('split', splits), ('cluster_id', clusters)]:
        if selected is not None:
            mask &= frame[col].isin(selected)
    if max_age is not None:
        exact = number(frame, 'age_accepted')
        lo = exact.fillna(number(frame, 'age_estimated_lower'))
        hi = exact.fillna(number(frame, 'age_estimated_upper'))
        mask &= lo.ge(0) & lo.le(hi) & hi.le(max_age)
    if exclude_ended:
        mask &= ~frame['recruitment_excluded'].eq(True).fillna(False)
    return frame.loc[mask].copy()


def map_data(frame, x, y):
    if x == y or not all(c in frame and PC_PATTERN.fullmatch(c) for c in (x, y)):
        raise ValueError('Select two different available saved components.')
    out = frame.loc[number(frame, x).notna() & number(frame, y).notna()].copy()
    out['map_x'], out['map_y'] = number(out, x), number(out, y)
    return out


def cluster_summary(frame):
    if frame.empty:
        return pd.DataFrame(columns=['cluster_id', 'archetype', 'profiles', 'distinct_players', 'median_minutes', 'profile_share_pct'])
    out = (frame.groupby(['cluster_id', 'archetype'], dropna=False, observed=True)
           .agg(profiles=('player_id', 'size'), distinct_players=('player_id', 'nunique'), median_minutes=('minutes', 'median')).reset_index())
    out['profile_share_pct'] = 100 * out.profiles / len(frame)
    return out.sort_values('cluster_id', kind='stable').reset_index(drop=True)


def training_diagnostics(source, registry, role):
    """Recover exact PCA axis weights from saved training z and PC scores.

    For centered X and score t=Xv, Cov(X,t)/Var(t)=v.  Explained
    variance share is Var(t)/sum_j Var(X_j). No estimator is fitted.
    Reject inconsistent inputs rather than presenting approximate loadings.
    """
    pcs = validate_role(source, role)
    train = source.loc[source.split.eq('train')]
    cols = registry.loc[registry.primary_position.eq(role), 'matrix_column'].tolist()
    if len(cols) < 2 or len(set(cols)) != len(cols) or not set(cols) <= set(train) or len(train) < 3:
        raise ValueError('Original PCA feature registry or training data unavailable.')
    if role == 'Winger' and len(cols) != 8:
        raise ValueError('Expected original eight-feature Winger PCA space.')
    X = train[cols].to_numpy(dtype=float)
    T = train[pcs].to_numpy(dtype=float)
    if not np.isfinite(X).all() or not np.isfinite(T).all():
        raise ValueError('Nonfinite original training data.')
    X = X - X.mean(axis=0)
    T = T - T.mean(axis=0)
    if not np.allclose(X.std(axis=0, ddof=0), 1, atol=1e-6):
        raise ValueError('Original standardized training features are inconsistent.')
    denom = np.sum(T*T, axis=0)
    if np.any(denom <= 0):
        raise ValueError('Zero-variance saved component.')
    weights = (X.T @ T) / denom
    if (not np.allclose(weights.T @ weights, np.eye(len(pcs)), atol=1e-6) or
        not np.allclose(X @ weights, T, atol=1e-6, rtol=1e-6)):
        raise ValueError('Saved coordinates do not match the original PCA feature space.')
    ratio = denom / np.sum(X*X)
    if np.any(ratio <= 0) or ratio.sum() > 1+1e-6:
        raise ValueError('Invalid explained variance.')
    variance = pd.DataFrame({'component':pcs, 'explained_pct':ratio*100, 'cumulative_pct':np.cumsum(ratio)*100})
    loadings = pd.DataFrame(weights, index=[c.removeprefix('z__') for c in cols], columns=pcs).rename_axis('feature').reset_index()
    means = train.groupby('cluster_id', observed=True)[cols].mean().rename(columns=lambda c:c.removeprefix('z__')).reset_index()
    return variance, loadings, means


def verify_projection_match(release, source, role):
    """Check original and release identity, scores and assignments before diagnostics."""
    pcs = validate_role(release, role)
    if pcs != validate_role(source, role):
        raise ValueError('Original and release PCA component sets differ.')
    a = release.set_index(KEY, verify_integrity=True).sort_index()
    b = source.set_index(KEY, verify_integrity=True).sort_index()
    if not a.index.equals(b.index) or not a.split.equals(b.split):
        raise ValueError('Original and release profile populations differ.')
    for col in ['cluster_id', 'minutes'] + pcs:
        if not np.allclose(a[col].to_numpy(float), b[col].to_numpy(float), rtol=1e-9, atol=1e-9, equal_nan=True):
            raise ValueError('Original and release PCA coordinates or assignments differ.')


def component_descriptions(variance, weights, label_feature):
    """Readable, evidence-based axis summaries; never infer a football role.

    Largest absolute component coefficients determine the headline. Positive
    and negative coefficient lists explain direction, not an ability rating.
    The original PCA coordinates and signs are unchanged.
    """
    result = {}
    for row in variance.itertuples(index=False):
        c = row.component
        if c not in weights or not np.isfinite(row.explained_pct):
            continue
        pairs = [(str(f), float(v)) for f, v in zip(weights.feature, weights[c])
                 if np.isfinite(v) and abs(v) > 1e-10]
        pairs.sort(key=lambda item: (-abs(item[1]), item[0]))
        if not pairs:
            continue
        pc = 'PC' + str(int(c.split('_')[1]))
        headline = ' / '.join(label_feature(f) for f, _ in pairs[:2])
        # The same metric may have different coefficient signs on each axis.
        positive = [label_feature(f) for f, v in pairs if v > 0][:3]
        negative = [label_feature(f) for f, v in pairs if v < 0][:3]
        result[c] = dict(label=f'{headline} · {pc} ({row.explained_pct:.1f}% variance)',
                         short=f'{headline} · {pc}', positive=positive, negative=negative)
    return result


def scatter_figure(data, x, y, *, color='archetype', highlights=(), variance=None, axis_labels=None):
    import plotly.graph_objects as go
    if color not in ('archetype', 'comp', 'split', 'cluster_id'):
        raise ValueError('Unsupported PCA grouping.')
    fig = go.Figure()
    for label, g in data.groupby(color, dropna=False, sort=True, observed=True):
        hover = np.column_stack([g.player, g.profile_last_team, g.season, g.comp, g.minutes, g.archetype, g.split,
                                 g.get('assignment_warning', pd.Series('Not available', index=g.index)), g.player_id])
        fig.add_trace(go.Scattergl(x=g.map_x, y=g.map_y, mode='markers', name=str(label),
            customdata=hover, marker=dict(size=7, opacity=.65),
            hovertemplate='%{customdata[0]} · %{customdata[1]}<br>Season %{customdata[2]} · %{customdata[3]}<br>%{customdata[4]} min · %{customdata[5]}<br>Split: %{customdata[6]}<br>Warning: %{customdata[7]}<br>ID %{customdata[8]}<br>x=%{x:.3f}, y=%{y:.3f}<extra></extra>'))
    chosen = set(highlights)
    if chosen:
        selected = data.loc[[profile_key(r) in chosen for _,r in data.iterrows()]]
        if len(selected):
            fig.add_trace(go.Scatter(x=selected.map_x,y=selected.map_y,mode='markers+text',text=selected.player,
                textposition='top center',name='Highlighted',marker=dict(size=14,color='#35d5ad',line=dict(color='white',width=1.5)),
                hovertemplate='%{text}<extra>Highlighted profile</extra>'))
    def axis(c):
        if axis_labels and c in axis_labels:
            return axis_labels[c]
        label = 'PC'+str(int(c.split('_')[1]))
        return f'{label} ({variance[c]:.1f}% variance)' if variance is not None and c in variance else label
    fig.update_layout(template='plotly_dark',height=620,legend=dict(orientation='h'),
        xaxis_title=axis(x),yaxis_title=axis(y),margin=dict(l=20,r=20,t=40,b=30),
        paper_bgcolor='rgba(0,0,0,0)',dragmode='pan')
    fig.update_yaxes(scaleanchor='x',scaleratio=1)
    return fig
