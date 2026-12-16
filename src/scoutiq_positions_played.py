"""Display-only positions played from recorded match appearances. No tracking inference."""
import math
import numpy as np
import pandas as pd
import plotly.graph_objects as go

# Source codes verified against src/pipeline/clean.py POSITION_MAP.
# Coordinates are schematic formation slots, never observed player locations.
POSITIONS = {
    'GK': ('GK', 'Goalkeeper', 34, 8),
    'DC': ('CB', 'Centre-back', 34, 23),
    'DL': ('LB', 'Left-back', 10, 26),
    'DR': ('RB', 'Right-back', 58, 26),
    'DMC': ('DM', 'Defensive midfield', 34, 39),
    'DML': ('LWB', 'Left wide defender', 8, 42),
    'DMR': ('RWB', 'Right wide defender', 60, 42),
    'MC': ('CM', 'Central midfield', 34, 54),
    'ML': ('LM', 'Left midfield', 9, 58),
    'MR': ('RM', 'Right midfield', 59, 58),
    'AMC': ('AM', 'Attacking midfield', 34, 71),
    'AML': ('LW', 'Left winger', 10, 77),
    'AMR': ('RW', 'Right winger', 58, 77),
    'FWL': ('LF', 'Left forward', 15, 94),
    'FWR': ('RF', 'Right forward', 53, 94),
    'FW': ('CF', 'Centre-forward', 34, 94),
}
UNKNOWN = 'Unknown'
COLUMNS = ['Code','Position','Appearances','Minutes','Share (%)','Goals','Assists']


def season_start(code):
    s=str(code)
    if len(s)!=4 or not s.isdigit() or (int(s[:2])+1)%100!=int(s[2:]):
        raise ValueError(f'Unrecognized season: {s}')
    return 2000+int(s[:2])


def season_options(matches):
    return sorted({str(s) for s in matches['season'].dropna()}, key=season_start, reverse=True)


def season_label(code):
    if code is None: return 'All recorded career'
    y=season_start(code)
    return f'{y}/{str(y+1)[-2:]}'


def _complete_sum(values):
    v=pd.to_numeric(values,errors='coerce').astype(float)
    if not (np.isfinite(v)&v.ge(0)&v.mod(1).eq(0)).all(): return None
    return int(v.sum())


def position_summary(matches, season=None):
    """Single player; one recorded position per positive-minute match appearance.

    Aggregates across covered leagues/clubs. Missing position stays off pitch.
    Goals/assists are the totals in those appearances, not position-interval totals.
    """
    required={'match_id','player_id','season','position','minutes'}
    if not required<=set(matches): raise ValueError('Missing recorded appearance fields')
    f=matches.copy()
    if f.empty: return pd.DataFrame(columns=COLUMNS)
    if f[['match_id','player_id','season']].isna().any().any() or f.player_id.astype(str).nunique()!=1:
        raise ValueError('Expected one player with valid match identity')
    if f.match_id.astype(str).duplicated().any(): raise ValueError('Duplicate player-match appearance')
    for s in f.season.unique(): season_start(s)
    mins=pd.to_numeric(f.minutes,errors='coerce').astype(float)
    if not (np.isfinite(mins)&mins.ge(0)&mins.mod(1).eq(0)).all():
        raise ValueError('Invalid appearance minutes')
    f['minutes']=mins
    f=f.loc[f.minutes.gt(0)]
    if season is not None:
        season_start(season)
        f=f.loc[f.season.astype(str).eq(str(season))]
    if f.empty: return pd.DataFrame(columns=COLUMNS)
    codes=f.position.astype('string').str.strip().str.upper()
    f['Code']=codes.where(codes.isin(POSITIONS),UNKNOWN).fillna(UNKNOWN)
    total=f.minutes.sum()
    rows=[]
    for code,g in f.groupby('Code',sort=True):
        rows.append({'Code':code,'Position':POSITIONS[code][1] if code in POSITIONS else 'Position not recorded',
                     'Appearances':len(g),'Minutes':int(g.minutes.sum()),'Share (%)':100*g.minutes.sum()/total,
                     'Goals':_complete_sum(g.goals) if 'goals' in g else None,
                     'Assists':_complete_sum(g.assists) if 'assists' in g else None})
    out=pd.DataFrame(rows,columns=COLUMNS).sort_values(['Minutes','Appearances','Position'],ascending=[False,False,True],kind='stable').reset_index(drop=True)
    if int(out.Minutes.sum())!=int(total) or int(out.Appearances.sum())!=len(f):
        raise ValueError('Position summary does not reconcile with appearances')
    return out


def position_figure(summary, size_by='Minutes'):
    if size_by not in ('Minutes','Appearances'): raise ValueError('Unknown marker size measure')
    if not set(COLUMNS)<=set(summary): raise ValueError('Missing position summary columns')
    fig=go.Figure()
    line=dict(color='#C8DED5',width=1.3)
    def rect(x0,y0,x1,y1,**kwargs):
        fig.add_shape(type='rect',x0=x0,y0=y0,x1=x1,y1=y1,line=line,layer='below',**kwargs)
    def circle(x,y,r):
        fig.add_shape(type='circle',x0=x-r,y0=y-r,x1=x+r,y1=y+r,line=line,layer='below')
    rect(0,0,68,105)
    for y in [0,105]:
        d=1 if y==0 else -1
        rect(13.84,min(y,y+d*16.5),54.16,max(y,y+d*16.5))
        rect(24.84,min(y,y+d*5.5),43.16,max(y,y+d*5.5))
        rect(30.34,min(y,y-d*2),37.66,max(y,y-d*2))
        circle(34,y+d*11,.18)
    fig.add_shape(type='line',x0=0,x1=68,y0=52.5,y1=52.5,line=line,layer='below')
    circle(34,52.5,9.15); circle(34,52.5,.18)
    known=summary.loc[summary.Code.isin(POSITIONS)].copy()
    if not known.empty:
        total=float(summary[size_by].sum())
        if total<=0: raise ValueError('Invalid position marker denominator')
        # Area follows share, with a readable minimum and bounded maximum.
        sizes=[max(22,58*math.sqrt(float(v)/total)) for v in known[size_by]]
        p=[POSITIONS[c] for c in known.Code]
        def fmt(v): return 'Not available' if pd.isna(v) else str(int(v))
        hover=[[r['Position'],f"{int(r['Appearances']):,}",f"{int(r['Minutes']):,}",f"{r['Share (%)']:.1f}%",fmt(r['Goals']),fmt(r['Assists'])] for _,r in known.iterrows()]
        fig.add_trace(go.Scatter(x=[v[2] for v in p],y=[v[3] for v in p],mode='markers+text',text=[v[0] for v in p],
            textposition='middle center',textfont=dict(color='#102A26',size=11),
            marker=dict(size=sizes,color='#E0F7EB',line=dict(color='#153F36',width=1.5),opacity=.96),
            customdata=hover,hovertemplate='<b>%{customdata[0]}</b><br>Appearances: %{customdata[1]}<br>Minutes: %{customdata[2]} (%{customdata[3]})<br>Goals: %{customdata[4]}<br>Assists: %{customdata[5]}<extra></extra>',showlegend=False))
    else:
        fig.add_annotation(x=34,y=52.5,text='No known positions',showarrow=False,font=dict(color='white',size=13),bgcolor='#153F36')
    fig.update_layout(height=490,template='plotly_dark',paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='#1D594A',
        margin=dict(l=8,r=8,t=8,b=8),xaxis=dict(range=[-3,71],visible=False,fixedrange=True,constrain='domain'),
        yaxis=dict(range=[-4,109],visible=False,fixedrange=True,scaleanchor='x',scaleratio=1,constrain='domain'),
        hoverlabel=dict(bgcolor='#163C35',font_color='white'))
    return fig
