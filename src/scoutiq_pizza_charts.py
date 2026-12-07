"""Read-only percentile pizza charts; no model, benchmark or source changes."""
import math
import textwrap
import numpy as np
import pandas as pd
import plotly.graph_objects as go

# Colors indicate numeric bands, never good/bad or recruitment suitability.
BANDS = ((25, '#B77938'), (50, '#64748B'), (75, '#457B9D'), (101, '#0D9488'))


def percentile_color(value):
    v = float(value)
    if not math.isfinite(v) or not 0 <= v <= 100:
        raise ValueError('Expected a finite percentile from 0 to 100')
    return next(color for upper, color in BANDS if v < upper)


def align_pizza_tables(tables):
    """First-table order, shared valid axes by feature ID, no zero imputation.

    Single charts retain every available valid axis. Comparisons use the same
    axes in the same order and identical radius scale for every profile.
    """
    cols = ['Feature ID', 'Feature', 'Percentile']
    if not tables:
        return []
    indexed = []
    for table in tables:
        t = table.loc[:, cols].copy().set_index('Feature ID', verify_integrity=True)
        if t.index.isna().any():
            raise ValueError('Missing feature ID')
        t['Percentile'] = pd.to_numeric(t['Percentile'], errors='coerce').astype(float)
        indexed.append(t)
    first = indexed[0]
    aligned = [t.reindex(first.index) for t in indexed]
    good = np.ones(len(first), dtype=bool)
    for t in aligned:
        v = t['Percentile'].to_numpy(dtype=float, na_value=np.nan)
        good &= np.isfinite(v) & (v >= 0) & (v <= 100)
    keys = first.index[good]
    result = []
    for t in aligned:
        part = t.loc[keys].copy()
        part['Feature'] = first.loc[keys, 'Feature']
        result.append(part.reset_index())
    return result


def _wrap(label, width=20):
    # Plotly categorical tick labels may contain <br>; do not interpret source
    # strings as HTML. The IDs themselves are not displayed.
    from html import escape
    return '<br>'.join(escape(x) for x in textwrap.wrap(str(label), width=width,
                            break_long_words=False, break_on_hyphens=False))


def pizza_figure(table, name=None):
    """An independent 0–100 radial bar chart, with readable metric labels."""
    aligned = align_pizza_tables([table])[0]
    if len(aligned) < 3:
        raise ValueError('At least three finite percentile metrics are required')
    n = len(aligned)
    theta = (np.arange(n) * 360.0 / n).tolist()
    widths = [360.0 / n * .91] * n
    vals = aligned.Percentile.tolist()
    labels = aligned.Feature.astype(str).tolist()
    from html import escape
    fig = go.Figure()
    # A subtle full-length track makes low/zero ranks visible without changing
    # the recorded value. Explicit radial bases prevent Plotly from stacking
    # the foreground above the 100-point track (even in overlay mode).
    fig.add_trace(go.Barpolar(r=[100] * n, theta=theta, width=widths, base=0,
                              marker=dict(color='rgba(130,150,160,0.13)', line=dict(width=0)),
                              hoverinfo='skip', showlegend=False, name='Scale'))
    fig.add_trace(go.Barpolar(r=vals, theta=theta, width=widths, base=0,
                              marker=dict(color=[percentile_color(v) for v in vals],
                                          line=dict(color='rgba(255,255,255,0.22)', width=1)),
                              customdata=[[escape(label)] for label in labels],
                              hovertemplate='%{customdata[0]}: %{r:.1f} percentile<extra></extra>',
                              showlegend=False, name='Percentile'))
    # All exact values stay accessible in hover, including zero through a marker.
    fig.add_trace(go.Scatterpolar(r=vals, theta=theta, mode='markers',
                                  marker=dict(size=5,color='#E6F1F2',line=dict(width=0)),
                                  customdata=[[escape(label)] for label in labels],
                                  hovertemplate='%{customdata[0]}: %{r:.1f} percentile<extra></extra>',
                                  showlegend=False, name='Percentile values'))
    fig.update_layout(template='plotly_dark', barmode='overlay', height=500,
                      paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=95,r=95,t=55,b=55),
                      title=dict(text=_wrap(name, 48),x=.5,font=dict(size=14)) if name else None,
                      polar=dict(bgcolor='rgba(0,0,0,0)',
                          radialaxis=dict(range=[0,100],tickvals=[25,50,75,100],tickfont=dict(size=9),
                                          gridcolor='rgba(130,150,160,0.32)'),
                          angularaxis=dict(direction='clockwise',rotation=90,tickmode='array',
                                           tickvals=theta,ticktext=[_wrap(s) + f'<br><b>{v:.1f}</b>' for s,v in zip(labels,vals)],
                                           tickfont=dict(size=10),gridcolor='rgba(130,150,160,0.24)')))
    return fig
