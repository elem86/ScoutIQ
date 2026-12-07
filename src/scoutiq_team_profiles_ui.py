"""Scout-first team profiles, isolated from existing player/model pages."""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from src.scoutiq_team_profiles import (source_stamp, read_fixtures, load_scope, team_summary,
    benchmark, squad_minutes, recent_matches, formation_summary, METRICS, DEFAULT_RADAR)
from src.scoutiq_nine_role_app_support import league_label, season_label
from src.scoutiq_visual_ui import plot


@st.cache_data(max_entries=2,show_spinner=False)
def _fixtures(root,stamp):
    return read_fixtures(root)


@st.cache_data(max_entries=3,show_spinner='Aggregating recorded team match statistics…')
def _scope(root,stamp,comp,season):
    return load_scope(root,_fixtures(root,stamp),comp,season)


def clear_team_cache():
    _scope.clear(); _fixtures.clear()


def format_season(s):
    try: return season_label(2000+int(str(s)[:2]))
    except (ValueError,TypeError): return str(s)


def format_value(v,places=2):
    return f'{v:,.{places}f}' if pd.notna(v) and np.isfinite(v) else '—'


def _table(t):
    st.dataframe(t,hide_index=True,width='stretch',column_config={
        'Value':st.column_config.NumberColumn(format='%.2f'),
        'Percentile':st.column_config.ProgressColumn(min_value=0,max_value=100,format='%.1f'),
        'League median':st.column_config.NumberColumn(format='%.2f')})


def _radar(tables,names,ids,*,key='team_radar'):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    if chart_style(key) == 'Pizza':
        pizza_tables = [t.rename(columns={'Metric ID':'Feature ID','Metric':'Feature'}).set_index('Feature ID').reindex(ids).reset_index() for t in tables]
        render_pizzas(pizza_tables,names,key=key)
        return
    aligned=[t.set_index('Metric ID').reindex(ids) for t in tables]
    valid=[i for i in ids if all(pd.notna(t.loc[i,'Percentile']) for t in aligned)]
    if len(valid)<3:
        st.info('At least three benchmarked metrics shared by the selected clubs are needed for a radar. The table remains available.'); return
    labels=[METRICS[i][0] for i in valid]
    fig=go.Figure()
    for t,name,color in zip(aligned,names,['#35D5AD','#F3AF65']):
        vals=t.loc[valid,'Percentile'].tolist()
        fig.add_trace(go.Scatterpolar(r=vals+[vals[0]],theta=labels+[labels[0]],name=name,mode='lines+markers',line=dict(color=color,width=2.5),hovertemplate='%{theta}: %{r:.1f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark',height=490,polar=dict(radialaxis=dict(range=[0,100],tickvals=[25,50,75,100])),margin=dict(l=100,r=100,t=55,b=60),legend=dict(orientation='h'))
    plot(fig,key)
    st.caption('Numeric league percentiles, not ratings. A high value for tackles, clearances or long balls may reflect context or style, not superior performance.')


def _describe(t):
    candidates=t.loc[~t.Category.eq('Results')&t.Percentile.notna()]
    if candidates.empty:
        st.info('Not enough comparable league evidence for a statistical style summary.'); return
    hi=candidates.loc[candidates.Percentile.ge(75)].sort_values('Percentile',ascending=False).head(4)
    lo=candidates.loc[candidates.Percentile.le(25)].sort_values('Percentile').head(4)
    a,b=st.columns(2)
    for panel,subset,label in [(a,hi,'Higher than most league peers'),(b,lo,'Lower than most league peers')]:
        with panel:
            st.markdown('**'+label+'**')
            if subset.empty: st.caption('No selected extremes.')
            for _,r in subset.iterrows():
                st.write(f"{r.Metric}: {format_value(r.Value)} · {r.Percentile:.0f}th percentile")
    st.caption('A descriptive summary of observed match statistics. It does not infer formation in possession, pressing intensity, tactical instructions, or recruitment fit.')


def _form(g):
    window=st.selectbox('Recent recorded matches',[5,10,20],key='team_form_n')
    recent=recent_matches(g,window)
    st.caption(f'{len(recent)} recorded fixtures in selected scope · chronological result sequence')
    st.write('  '.join(recent.result.tolist()))
    a,b,c=st.columns(3)
    a.metric('Points / match',format_value(recent.points.mean()))
    b.metric('Goals scored',int(recent.goals_for.sum()))
    c.metric('Goals conceded',int(recent.goals_against.sum()))
    fig=go.Figure()
    for col,label,color in [('xg','Expected goals','#35D5AD'),('opp_xg','Expected goals against','#F3AF65')]:
        fig.add_trace(go.Scatter(x=recent.date,y=recent[col],text=recent.opponent,mode='lines+markers',connectgaps=False,name=label,line=dict(color=color),hovertemplate='%{x|%d %b %Y} · %{text}<br>%{y:.2f}<extra>%{fullData.name}</extra>'))
    fig.update_layout(template='plotly_dark',height=340,yaxis_title='Expected goals',legend=dict(orientation='h'),margin=dict(l=25,r=25,t=35,b=35))
    plot(fig,'team_recent_xg')
    logs=g.sort_values(['date','match_id'],ascending=False).copy()
    logs['Date']=logs.date.dt.strftime('%Y-%m-%d')
    logs['Score (team–opponent)']=logs.goals_for.astype(int).astype(str)+'–'+logs.goals_against.astype(int).astype(str)
    logs['Event coverage']=np.where(logs.event_coverage&logs.opponent_coverage,'Both teams',np.where(logs.event_coverage,'Selected team only',np.where(logs.opponent_coverage,'Opponent only','Unavailable')))
    st.dataframe(logs[['Date','opponent','venue','Score (team–opponent)','result','formation','xg','opp_xg','shots','opp_shots','passes','Event coverage']].rename(columns={'opponent':'Opponent','venue':'Venue','result':'Result','formation':'Recorded formation','xg':'xG','opp_xg':'xGA','shots':'Shots','opp_shots':'Shots faced','passes':'Passes'}),hide_index=True,width='stretch')


def team_page(engine,root,open_profile,save_profile_button):
    st.title('Team statistical profiles')
    st.caption('Explore how clubs play in recorded league matches. Team statistics use match evidence, not averages of player-season profiles.')
    try:
        stamp=source_stamp(root); fixtures=_fixtures(str(root),stamp)
    except (OSError,ValueError,ImportError,KeyError) as exc:
        st.warning(f'Team source files unavailable ({type(exc).__name__}). Check the local cleaned match and player-match Parquet files.'); return
    if fixtures.empty: st.info('No recorded fixtures.'); return
    a,b=st.columns(2)
    comps=sorted(fixtures.comp.dropna().astype(str).unique())
    if not comps: st.info('No competitions.'); return
    comp=a.selectbox('Competition',comps,format_func=league_label,key='team_comp')
    seasons=sorted(fixtures.loc[fixtures.comp.astype(str).eq(comp),'season'].dropna().astype(str).unique(),reverse=True)
    if not seasons: st.info('No seasons.'); return
    season=b.selectbox('Season',seasons,format_func=format_season,key='team_season_'+comp)
    try: frame,appearances=_scope(str(root),stamp,comp,season)
    except (OSError,ValueError,ImportError,KeyError,TypeError) as exc:
        st.error(f'Unable to prepare team profiles ({type(exc).__name__}): {exc}'); return
    st.caption('Results describe only included clean fixtures; not an official league table. Partial seasons and excluded matches may affect comparisons.')
    full=team_summary(frame)
    names={r.team_id:f'{r.team} (ID {r.team_id})' for r in full.itertuples()}
    options=sorted(names,key=lambda i:names[i].lower())
    scope=comp+'_'+season
    a,b=st.columns(2)
    team=a.selectbox('Club',options,format_func=names.__getitem__,key='team_club_'+scope)
    venue=b.radio('Match venue',['All matches','Home','Away'],horizontal=True,key='team_venue')
    selected=frame if venue=='All matches' else frame.loc[frame.venue.eq(venue)]
    summary=team_summary(selected)
    g=selected.loc[selected.team_id.eq(team)].copy()
    if g.empty: st.info('No recorded matches for this club in the selected venue.'); return
    q=summary.loc[summary.team_id.eq(team)].iloc[0]
    st.subheader(str(q.team))
    a,b,c,d=st.columns(4)
    a.metric('Recorded matches',int(q.matches)); b.metric('Points / match',format_value(q.ppg)); c.metric('Goals for / against',f'{q.goals_for} / {q.goals_against}'); d.metric('W–D–L',f'{q.wins}–{q.draws}–{q.losses}')
    a,b,c=st.columns(3)
    a.metric('xG / match',format_value(q.xgf)); a.caption(f'{q["n__xgf"]}/{q.matches} valid matches')
    b.metric('xGA / match',format_value(q.xga)); b.caption(f'{q["n__xga"]}/{q.matches} valid matches')
    c.metric('Both teams’ event coverage',f'{q.paired_event_matches}/{q.matches}')
    if q.event_matches<q.matches or q.paired_event_matches<q.matches:
        st.warning('Some fixtures have incomplete recorded lineup evidence. Event metrics omit affected team sides; scores remain included. Check the per-metric valid-match counts.')
    st.caption('Events are aggregated from all recorded player rows, including zero-minute event rows. Eleven identified starters and known starter status are required for each event side. This is a coverage screen, not proof that every event is present.')
    t=benchmark(summary,team)
    tab1,tab2,tab3,tab4,tab5=st.tabs(['Playing style','Compare clubs','Match history','Squad & roles','League overview'])
    with tab1:
        _describe(t)
        ids=st.multiselect('Chart statistics',list(METRICS),default=DEFAULT_RADAR,format_func=lambda m:METRICS[m][0],max_selections=12,key='team_radar_metrics')
        _radar([t],[names[team]],ids)
        st.caption('Peer pool: same competition, season and venue selection, at least five valid fixtures and 80% metric coverage per club; at least five qualifying clubs per metric. Each metric uses its own valid fixtures. Ratios are ratios of summed counts, not averages of match percentages.')
        st.caption('Pass share is a share of recorded pass attempts, not ball possession. Long balls per 100 passes is a recorded event ratio, not a direct tactical label.')
        _table(t.drop(columns=['Metric ID']))
        st.subheader('Recorded formations')
        st.dataframe(formation_summary(g),hide_index=True,width='stretch')
        st.caption('Provider-recorded formation; no inference about in-match tactical shape.')
    with tab2:
        other_opts=[i for i in options if i!=team and i in set(summary.team_id)]
        if not other_opts: st.info('No other club available in this scope.')
        else:
            other=st.selectbox('Compare with another club',other_opts,format_func=names.__getitem__,key='team_compare_'+scope+'_'+team+'_'+venue)
            t2=benchmark(summary,other)
            x=t.set_index('Metric ID'); y=t2.set_index('Metric ID').reindex(x.index)
            c=pd.DataFrame({'Metric':x.Metric,'Category':x.Category,names[team]+' value':x.Value,names[other]+' value':y.Value,names[team]+' percentile':x.Percentile,names[other]+' percentile':y.Percentile,names[team]+' valid matches':x['Valid matches'],names[other]+' valid matches':y['Valid matches'],'Numeric percentile gap':x.Percentile-y.Percentile}).reset_index(drop=True)
            # Use a separate chart key; tabs are rendered together.
            ids2=st.multiselect('Comparison statistics',list(METRICS),default=DEFAULT_RADAR,format_func=lambda m:METRICS[m][0],max_selections=12,key='team_compare_metrics')
            _radar([t,t2],[names[team],names[other]],ids2,key='team_compare_pizza')
            selected_metrics=[METRICS[m][0] for m in ids2]
            gap=c.loc[c.Metric.isin(selected_metrics)&c['Numeric percentile gap'].notna()]
            if len(gap):
                fig=go.Figure()
                for club,color in [(team,'#35D5AD'),(other,'#F3AF65')]:
                    fig.add_trace(go.Bar(y=gap.Metric,x=gap[names[club]+' percentile'],name=names[club],orientation='h',marker_color=color))
                fig.update_layout(template='plotly_dark',barmode='group',height=max(330,len(gap)*52+100),xaxis=dict(range=[0,100],title='Numeric league percentile'),yaxis=dict(autorange='reversed'),legend=dict(orientation='h'))
                plot(fig,'team_compare_chart')
            else: st.info('No shared benchmarked metrics selected.')
            st.dataframe(c,hide_index=True,width='stretch')
            st.caption('Numeric gaps are not automatically strengths or weaknesses. Both clubs use the same comparison scope; missing values remain blank.')
    with tab3: _form(g)
    with tab4:
        st.caption('Minutes and appearances are recorded for this specific club and selected fixtures, including transfers. The player profile link opens the competition-season-position profile, which may include another club in that season.')
        squad=squad_minutes(appearances,team,g.match_id)
        if squad.empty: st.info('No positive-minute appearances recorded.')
        else:
            st.dataframe(squad.drop(columns='player_id'),hide_index=True,width='stretch')
            # Navigation resolves only exact available profiles; no name fallback.
            # Engine catalogue is ML-ready only; descriptive-only profiles can still
            # be located through Player Explorer rather than guessing eligibility.
            available=engine.profiles()
            available=available.loc[available.comp.astype(str).eq(comp)&available.season.astype(str).eq(season)]
            keys={(str(r.player_id),str(r.position_group_observed)):(comp,season,int(r.player_id),str(r.position_group_observed)) for r in available.itertuples()}
            choices={(r.player_id,r.Role):f'{r.Player} · {r.Role} · {r.Minutes:,.0f} club minutes · ID {r.player_id}' for r in squad.itertuples() if (r.player_id,r.Role) in keys}
            st.caption('Direct links below include verified ML-index profiles only; other squad members can be found in Player Explorer.')
            if choices:
                chosen=st.selectbox('Open squad player profile',list(choices),format_func=choices.__getitem__,index=None,key='team_squad_'+scope+'_'+team+'_'+venue)
                if chosen is not None:
                    k=keys[chosen]
                    st.button('Open player profile',on_click=open_profile,args=(k,),key='team_squad_open')
                    save_profile_button(engine.reference(*k),'team_squad_save')
    with tab5:
        st.caption('Recorded fixture results and event averages, not official standings. No tie-break ranking or cross-league adjustment.')
        cols=['team','matches','wins','draws','losses','points','ppg','goals_for','goals_against','xgf','xga','event_matches','paired_event_matches']
        st.dataframe(summary[cols].sort_values(['ppg','team'],ascending=[False,True]).rename(columns={'team':'Club','matches':'Matches','wins':'Wins','draws':'Draws','losses':'Losses','points':'Points','ppg':'Points / match','goals_for':'Goals for','goals_against':'Goals against','xgf':'xG / match','xga':'xGA / match','event_matches':'Own event matches','paired_event_matches':'Both sides covered'}),hide_index=True,width='stretch')
        export=summary.drop(columns='team_id').to_csv(index=False).encode('utf-8')
        st.download_button('Download recorded team statistics (CSV)',export,file_name='scoutiq_team_statistics.csv',mime='text/csv',key='team_csv')
        st.caption('Local research only. Source rights unresolved; do not publish generated data.')
