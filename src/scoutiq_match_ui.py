"""Lazy match-level panel for full Player Profile; no DB writes or model changes."""
import pandas as pd
import streamlit as st
from src.scoutiq_match_analysis import (source_stamp, load_player_matches, reconcile_usage, filter_matches, available_metrics, match_values, rolling_display, recent_form, consistency, performance_figure, required_counts, metric_unit, WINDOWS)
from src.scoutiq_nine_role_app_support import profile_key, league_label, season_label, SCOUTING_METRICS_BY_ROLE
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_history import _season_start
from src.scoutiq_criteria_ui import metric_name
from src.scoutiq_visual_ui import plot


@st.cache_data(show_spinner=False,max_entries=24)
def cached_player_matches(root, player_id, stamp):
    # stamp is part of the cache key; no persistent cache or data exports.
    return load_player_matches(root,player_id)


def match_profile_panel(row, root, usage_loader):
    comp,season,pid,role=profile_key(row)
    k='match_history_'+'_'.join(map(str,(comp,season,pid,role)))
    st.subheader('Match logs & recent form')
    if not st.checkbox('Show match-level performance analysis',key=k+'_enabled'):
        st.caption('Explore individual appearances, trailing performance and match-to-match variation.')
        return
    try:
        with st.spinner('Loading recorded appearances and checking position-minute totals…'):
            matches=cached_player_matches(str(root),pid,source_stamp(root))
            reconcile_usage(matches,usage_loader(),pid)
    except (OSError,ValueError,ImportError,KeyError,TypeError) as exc:
        st.warning(f'Match-level evidence unavailable: {exc}'); return
    if matches.empty:
        st.info('No positive-minute appearances available.'); return
    st.caption('Positive-minute appearances only, within the five covered leagues. No unused substitutes, cup or international matches are inferred. The selected competition-season is the default; career scope may include matches after the selected profile.')
    periods=sorted(set(zip(matches.comp,matches.season)),key=lambda p:(_season_start(p[1]),p[0]),reverse=True)
    season_options=sorted(set(matches.season),key=_season_start,reverse=True)
    options=[(None,None)]+[(None,s) for s in season_options]+periods
    def scope_label(p):
        c,s=p
        if s is None: return 'All recorded career'
        return f'{season_label(_season_start(s))} · '+(league_label(c) if c is not None else 'All covered competitions')
    a,b=st.columns(2)
    scope=a.selectbox('Match history period',options,index=options.index((comp,season)) if (comp,season) in options else 0,format_func=scope_label,key=k+'_scope')
    period=filter_matches(matches,comp=scope[0],season=scope[1]); roles=sorted(period[ROLE].unique())
    role_options=[None]+roles
    selected=b.selectbox('Match recorded position',role_options,index=role_options.index(role) if role in roles else 0,format_func=lambda r:r if r is not None else 'All recorded positions',key=k+'_role_'+str(scope))
    f=filter_matches(period,role=selected)
    if f.empty: st.info('No appearances match this selection.'); return
    a,b,c,d=st.columns(4)
    a.metric('Appearances',len(f)); b.metric('Minutes',f'{f.minutes.sum():,.0f}')
    c.metric('Known starts',int(f.starter.eq('Starter').sum())); d.metric('Known substitute apps',int(f.starter.eq('Substitute').sum()))
    if f.starter.eq('Unknown').any(): st.caption(f'{f.starter.eq("Unknown").sum()} appearances have unknown starter status.')
    if f.date.duplicated().any(): st.caption('Appearances sharing a timestamp are ordered by match ID; exact order within that timestamp is not known.')
    options=available_metrics(f,selected)
    if not options: st.info('No available registered statistical metrics for this selection.'); return
    defaults=[m for m in SCOUTING_METRICS_BY_ROLE.get(selected or role,()) if m in options][:3] or options[:3]
    metrics=st.multiselect('Match performance metrics (up to six)',options,default=defaults,max_selections=6,format_func=metric_name,key=k+'_metrics_'+str(scope)+'_'+str(selected))
    if not metrics: st.info('Select at least one metric.'); return
    labels={m:metric_name(m).replace(' (total)','') for m in metrics}
    st.caption('Per-90 metrics use actual played minutes. Match percentages require at least one attempt; rolling percentages use summed attempts and the established 10/20-attempt minimum. Missing evidence is not zero.')
    logs,form,variation=st.tabs(['Match logs','Recent form & rolling performance','Consistency'])
    with logs:
        vals=match_values(f,metrics)
        t=vals.copy(); t['Date']=t.date.dt.strftime('%Y-%m-%d'); t['Season']=t.season.map(lambda s:season_label(_season_start(s))); t['Competition']=t.comp.map(league_label)
        cols=['Date','Season','Competition','team','opponent','venue',ROLE,'position','starter','minutes','match_id']
        names={'team':'Club','opponent':'Opponent','venue':'Venue',ROLE:'Recorded role','position':'Source position','starter':'Starter status','minutes':'Minutes','match_id':'Match ID'}
        for m in metrics:
            c='value__'+m; cols.append(c); names[c]=labels[m]+(' (match total)' if metric_unit(m)=='Match total' else '')
        if st.checkbox('Show underlying event counts',value=True,key=k+'_counts'):
            for c in sorted({c for m in metrics for c in required_counts(m)}|{'goals','assists','xg','xa'}):
                if c in t: cols.append(c); names[c]=c.replace('_',' ').capitalize()+' (events)'
        st.dataframe(t.sort_values(['date','match_id'],ascending=False)[cols].rename(columns=names).round(3),hide_index=True,width='stretch')
        separate=st.checkbox('Separate match metric scales',value=False,key=k+'_match_scales') if len(metrics)>1 else False
        st.markdown('**Individual match performance**')
        plot(performance_figure(vals,metrics,labels=labels,separate_scales=separate),k+'_individual_chart')
        st.caption('Each point is a recorded appearance, not a scheduled team fixture. Short appearances can produce extreme per-90 rates.')
    with form:
        window=st.radio('Trailing appearance window',WINDOWS,index=1,horizontal=True,format_func=lambda n:f'Last {n}',key=k+'_window')
        summary=recent_form(f,metrics,window)
        a,b,c=st.columns(3)
        a.metric('Recent appearances',f'{summary["appearances"]} / {window}'); b.metric('Recent minutes',f'{summary["minutes"]:,.0f}'); c.metric('Latest appearance',summary['end'].strftime('%d %b %Y'))
        if not summary['complete']: st.info('Partial recent sample: fewer qualifying appearances than the selected window. Full rolling values require a complete window.')
        if summary['minutes']<90: st.warning('Recent sample has fewer than 90 minutes; interpret rates cautiously.')
        st.caption(f'From {summary["start"]:%d %b %Y} to {summary["end"]:%d %b %Y}. Recent form uses the latest qualifying recorded appearances in this scope, not necessarily the latest real-world matches.')
        st.dataframe(pd.DataFrame([{'Metric':labels[m],'Unit':metric_unit(m,rolling=True),'Recent value':summary['values'][m]} for m in metrics]).round(3),hide_index=True,width='stretch')
        st.markdown('**Rolling performance**')
        st.caption('The rolling window controls the calculation; chart range controls how many appearance endpoints are displayed. Each point uses only qualifying appearances up to and including that match. Per-90 = 90 × sum(events) / sum(minutes); percentages = 100 × sum(successes) / sum(attempts). Totals are window totals. Career windows can span seasons and clubs; position filters can skip intervening appearances in other roles.')
        a,b=st.columns(2)
        display=a.selectbox('Rolling chart range',['Same as rolling window','Last 5 appearances','Last 10 appearances','Last 20 appearances','All qualifying appearances'],key=k+'_rolling_range')
        include_partial=b.checkbox('Include partial warm-up windows',value=True,key=k+'_rolling_partial',help='When earlier qualifying history is insufficient, use the available appearances and mark the point with an open circle. Turn off for full windows only.')
        limit={'Same as rolling window':window,'Last 5 appearances':5,'Last 10 appearances':10,'Last 20 appearances':20,'All qualifying appearances':None}[display]
        rolling=rolling_display(f,metrics,window,display_limit=limit,include_partial=include_partial)
        requested=min(len(f),limit) if limit is not None else len(f)
        full=int(rolling.window_complete.sum()); partial=len(rolling)-full
        st.caption(f'Showing {len(rolling)} of {requested} requested available appearance endpoints: {full} full windows and {partial} partial windows. Missing metric evidence remains a gap.')
        if partial:
            st.info('Open circles indicate partial warm-up windows (fewer than the selected number of appearances). Hover to see the actual sample size. Window totals from partial samples are not directly comparable with full-window totals; rates may be less stable.')
        if rolling.empty:
            st.info(f'At least {window} qualifying appearances are required for a full rolling window. Enable partial warm-up windows or widen the history scope.')
        else:
            separate=st.checkbox('Separate rolling metric scales',value=False,key=k+'_rolling_scales') if len(metrics)>1 else False
            plot(performance_figure(rolling,metrics,rolling=True,labels=labels,separate_scales=separate),k+'_rolling_chart')
            rt=rolling.copy(); rt['Date']=rt.date.dt.strftime('%Y-%m-%d'); rt['Window status']=rt.window_complete.map({True:'Full',False:'Partial'})
            cols=['Date','opponent','match_minutes','window_appearances','window_minutes','Window status']+['value__'+m for m in metrics]
            names={'opponent':'Opponent','match_minutes':'Match minutes','window_appearances':'Window appearances','window_minutes':'Window minutes',**{'value__'+m:labels[m]+(' (window total)' if metric_unit(m,rolling=True)=='Window total' else '') for m in metrics}}
            st.dataframe(rt[cols].iloc[::-1].rename(columns=names).round(3),hide_index=True,width='stretch')
    with variation:
        minimum=st.selectbox('Minimum minutes per appearance for consistency',[1,15,30,45,60,90],index=2,key=k+'_consistency_min')
        t=consistency(f,metrics,minimum); t['Unit']=t.metric.map(metric_unit); t['metric']=t.metric.map(labels)
        st.dataframe(t[['metric','Unit','eligible_matches','valid_matches','median','q25','q75','iqr','std']].rename(columns={'metric':'Metric','eligible_matches':'Eligible apps','valid_matches':'Valid apps','median':'Median','q25':'25th percentile','q75':'75th percentile','iqr':'IQR','std':'Sample SD'}).round(3),hide_index=True,width='stretch')
        st.caption('Unweighted distribution of individual match values after the minimum-minute filter. IQR is the middle 50% spread; sample SD measures variation in the same units. At least three finite appearances are required for spread estimates. Lower variation is not automatically better; role, opponents, tactics and minutes affect it. No universal consistency score is assigned.')
