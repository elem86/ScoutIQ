"""Streamlit visual explorer and extended profile reports."""
import streamlit as st
from src.scoutiq_criteria_search import METRICS, available_metrics
from src.scoutiq_criteria_ui import metric_name
from src.scoutiq_nine_role_app_support import profile_key, profile_label, league_label, season_label, radar_figure, SCOUTING_METRICS_BY_ROLE
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_visual_analysis import population, filter_population, full_report, scatter_data, scatter_figure, pizza_figure

CONFIG={'displaylogo':False,'toImageButtonOptions':{'format':'png','filename':'scoutiq_chart','scale':2}}


def metric_label(m):
    return f'{metric_name(m)} · {METRICS[m][0].replace("_"," ")}'


def plot(fig,key):
    st.plotly_chart(fig,width='stretch',config=CONFIG,key=key)
    st.caption('Download a PNG using the camera icon in the chart toolbar.')


def visual_page(profiles,raw,open_profile,save_profile_button):
    st.title('Visual analysis')
    st.caption('Explore statistical relationships by recorded position and season. Each point is one competition-season-player-position profile, not a distinct player.')
    if raw is None or profiles.empty:
        st.info('Full descriptive scouting data is required.'); return
    a,b,c=st.columns(3)
    role=a.selectbox('Position',sorted(profiles[ROLE].unique()),key='visual_role')
    seasons=profiles.loc[profiles[ROLE].eq(role),['season','season_start']].drop_duplicates().sort_values('season_start',ascending=False)
    options_season=dict(zip(seasons.season.astype(str),seasons.season_start))
    season=b.selectbox('Season',list(options_season),format_func=lambda s:season_label(options_season[s]),key='visual_season')
    scale=c.radio('Axis scale',['Raw statistics','Percentiles'],key='visual_scale')
    options=available_metrics(raw,role,season)
    if len(options)<2: st.info('Two available metrics are required.'); return
    k=f'{role}_{season}'
    a,b=st.columns(2)
    x=a.selectbox('X-axis',options,index=options.index('progressive_passes_p90') if 'progressive_passes_p90' in options else 0,format_func=metric_label,key=f'visual_x_{k}')
    ys=[m for m in options if m!=x]
    y=b.selectbox('Y-axis',ys,index=ys.index('ball_recoveries_p90') if 'ball_recoveries_p90' in ys else 0,format_func=metric_label,key=f'visual_y_{k}_{x}')
    a,b,c=st.columns(3)
    size=a.selectbox('Bubble size',['None','minutes']+options,index=1,format_func=lambda m:'Minutes played' if m=='minutes' else ('None' if m=='None' else metric_name(m)),key=f'visual_size_{k}')
    color=b.selectbox('Color by',['Competition','Archetype','None'],key='visual_color')
    median=c.checkbox('Candidate median lines',value=True,key='visual_median')
    comps=sorted(profiles.comp.unique())
    leagues=st.multiselect('Candidate competitions',comps,default=comps,format_func=league_label,key='visual_leagues')
    a,b,c=st.columns(3)
    mins=a.number_input('Minimum positional minutes',min_value=1,value=900,step=50,key='visual_mins')
    age=b.checkbox('Limit age',key='visual_age_on')
    age_max=b.number_input('Maximum season-start age',min_value=15,max_value=50,value=23,key='visual_age_max') if age else None
    ended=c.checkbox('Exclude known ended careers',value=False,key='visual_ended')
    metrics=list(dict.fromkeys([x,y]+([size] if size in METRICS else [])))
    try:
        frame,audit=population(raw,profiles,role,season,metrics)
    except ValueError as exc:
        st.warning(str(exc)); return
    candidates=filter_population(frame,leagues=leagues,min_minutes=mins,age_max=age_max,exclude_ended=ended)
    data=scatter_data(candidates,x,y,percentile=scale=='Percentiles',size=None if size=='None' else size)
    st.caption(f'{len(data):,} plotted profiles of {len(candidates):,} filtered candidates. Missing axis values or invalid bubble sizes are omitted. Percentile axes use the fixed 900+ minute same-role, same-season, all-league benchmark (at least 10 finite peers). Median lines describe the plotted candidates, not the benchmark.')
    if data.empty: st.info('No comparable points; try changing filters or metrics.'); return
    labels={profile_key(r):profile_label(r) for _,r in data.iterrows()}
    highlights=st.multiselect('Highlight profiles',list(labels),format_func=labels.__getitem__,max_selections=10,key=f'visual_highlights_{k}_{x}_{y}_{size}_{scale}')
    data['competition_label']=data.comp.map(league_label)
    data['archetype']=data.archetype.fillna('Not assigned').astype(str)
    axis=lambda m:metric_name(m)+(' · percentile' if scale=='Percentiles' else '')
    fig=scatter_figure(data,x_label=axis(x),y_label=axis(y),color={'Competition':'competition_label','Archetype':'archetype','None':None}[color],bubble=size!='None',median=median,highlights=highlights,percentile=scale=='Percentiles')
    plot(fig,'visual_scatter')
    with st.expander('Plotted statistics'):
        cols=['player','profile_last_team','competition_label','minutes',x,y,'pct__'+x,'pct__'+y]
        st.dataframe(data[cols].rename(columns={x:metric_name(x),y:metric_name(y),'pct__'+x:metric_name(x)+' percentile','pct__'+y:metric_name(y)+' percentile'}),hide_index=True,width='stretch',column_config={metric_name(x)+' percentile':st.column_config.NumberColumn(format='%.1f'),metric_name(y)+' percentile':st.column_config.NumberColumn(format='%.1f')})
    chosen=st.selectbox('Inspect or shortlist a plotted profile',list(labels),index=None,format_func=labels.__getitem__,key=f'visual_inspect_{k}_{x}_{y}_{size}_{scale}')
    if chosen is not None and chosen in labels:
        row=next(r for _,r in data.iterrows() if profile_key(r)==chosen)
        a,b=st.columns(2)
        with a: st.button('Open player profile',on_click=open_profile,args=(chosen,),key='visual_open')
        with b: save_profile_button(row,'visual_save')


def extended_profile_panel(row,raw,profiles):
    if raw is None: return
    role,season=str(row[ROLE]),str(row.season)
    options=available_metrics(raw,role,season)
    if not options: return
    key=profile_key(row); k='_'.join(map(str,key))
    with st.expander('Complete percentile report & custom charts',expanded=False):
        st.caption('Additional descriptive metrics; the existing scouting radar and similarity model remain unchanged. Higher numeric percentiles do not always indicate better performance.')
        mode=st.radio('Benchmark',['All covered leagues','Selected leagues','Age group'],horizontal=True,key=f'extended_mode_{k}')
        peer_leagues=None; lo=hi=None
        if mode=='Selected leagues':
            comps=sorted(profiles.comp.unique())
            peer_leagues=st.multiselect('Peer competitions',comps,default=[row.comp],format_func=league_label,key=f'extended_leagues_{k}')
        elif mode=='Age group':
            lo,hi=st.slider('Peer season-start age range',15,50,(18,23),key=f'extended_age_{k}')
        try:
            frame,audit=population(raw,profiles,role,season,options,peer_leagues=peer_leagues,peer_age_min=lo,peer_age_max=hi)
        except ValueError as exc:
            st.warning(str(exc)); return
        table=full_report(frame,key,options,audit)
        table['Feature']=table['Feature ID'].map(metric_name)
        st.caption(f'{role} · {season} · {audit["benchmark_profiles"]:,} peer profiles with 900+ positional minutes before metric missingness. Minimum 10 finite peers; uncertain ages must fall entirely inside the selected interval.')
        if row.minutes<900: st.warning('Selected profile has fewer than 900 minutes. Interpret rates and percentiles cautiously.')
        categories=list(dict.fromkeys(table.Category))
        selected=st.multiselect('Metric categories',categories,default=categories,key=f'extended_categories_{k}')
        for cat in selected:
            st.markdown('**'+cat.replace('_',' ').title()+'**')
            t=table.loc[table.Category.eq(cat),['Feature','Value','Percentile','Benchmark n','Direction']].copy()
            st.dataframe(t,hide_index=True,width='stretch',column_config={'Value':st.column_config.NumberColumn(format='%.3f'),'Percentile':st.column_config.ProgressColumn(min_value=0,max_value=100,format='%.1f')})
        st.caption('Totals favor more minutes. Direction is descriptive guidance, not a player-quality verdict. Missing statistics and insufficient peers stay blank.')
        eligible=table.loc[table.Percentile.notna(),'Feature ID'].tolist()
        if len(eligible)<3: st.info('At least three comparable metrics are required for a custom chart.'); return
        defaults=[m for m in SCOUTING_METRICS_BY_ROLE[role] if m in eligible][:8]
        if len(defaults)<3: defaults=eligible[:6]
        chosen=st.multiselect('Custom chart metrics',eligible,default=defaults,format_func=metric_name,max_selections=12,key=f'extended_chart_metrics_{k}_{mode}_{peer_leagues}_{lo}_{hi}')
        style=st.radio('Chart style',['Radar','Pizza'],horizontal=True,key=f'extended_chart_style_{k}')
        if len(chosen)<3: st.info('Select at least three metrics.'); return
        t=table.set_index('Feature ID').loc[chosen].reset_index()
        if style=='Pizza':
            from src.scoutiq_pizza_ui import render_pizzas
            render_pizzas([t],[f'{row.player} · {role} · {season}'],key=f'extended_plot_{k}',columns=1)
        else:
            fig=radar_figure([t],[str(row.player)])
            fig.update_layout(title=f'{row.player} · {role} · {season}',title_font_size=14)
            plot(fig,f'extended_plot_{k}')
