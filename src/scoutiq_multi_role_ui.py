"""Optional cross-position search; single-role templates are kept unchanged."""
import streamlit as st
from src.scoutiq_multi_role_search import common_metrics, search_multi_role
from src.scoutiq_criteria_search import METRICS, Criterion
from src.scoutiq_recruitment_weights import Preference
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_nine_role_app_support import profile_key, profile_label, league_label, season_label, age_label, sample_label


def multi_role_page(profiles, raw, open_profile, save_profile_button, metric_name):
    st.subheader('Search across recorded positions')
    st.caption('Discover shared statistical characteristics without locking the search to a single position. Each result is one exact competition-season-position profile, not a blend of roles.')
    roles=sorted(profiles[ROLE].dropna().unique())
    default=[r for r in ('Central midfielder','Attacking midfielder','Winger') if r in roles]
    if len(default)<2: default=roles[:2]
    selected=st.multiselect('Positions to include',roles,default=default,key='multi_roles')
    if len(selected)<2: st.info('Select at least two positions, or use Single position above.'); return
    years_by_role=[set(profiles.loc[profiles[ROLE].eq(r),'season_start'].dropna()) for r in selected]
    years=sorted(set.intersection(*years_by_role),reverse=True)
    if not years: st.info('No common recorded season for these positions.'); return
    c1,c2,c3=st.columns(3)
    year=c1.selectbox('Season',years,format_func=season_label,key='multi_year_'+ '|'.join(selected))
    seasons=profiles.loc[profiles.season_start.eq(year),'season'].astype(str).unique()
    if len(seasons)!=1: st.warning('Ambiguous season mapping.'); return
    season=seasons[0]; ctx='multi_'+str(season)+'_'+ '|'.join(selected)
    mins=c2.number_input('Minimum positional minutes',min_value=1,value=900,step=50,key='multi_mins')
    top=c3.selectbox('Results',[10,20,50,100],index=1,key='multi_top')
    leagues=sorted(profiles.comp.unique()); leagues=st.multiselect('Candidate competitions',leagues,default=leagues,format_func=league_label,key='multi_leagues')
    a,b,c=st.columns(3)
    age=a.checkbox('Limit season-start age',key='multi_age_enabled'); max_age=a.number_input('Maximum age',15,50,23,key='multi_age') if age else None
    exclude=b.checkbox('Exclude known ended careers',value=True,key='multi_exclude')
    distinct=c.checkbox('One result per player',value=True,key='multi_distinct')
    if distinct: st.caption('Keeps the highest-ranked qualifying exact profile per player, with minutes and exact key as deterministic tie-breakers. No positional minutes are combined.')
    benchmark=st.radio('Percentile benchmark',['Combined selected positions','Within each position'],horizontal=True,key='multi_benchmark')
    pooled=benchmark=='Combined selected positions'
    st.caption('Combined: one shared distribution across selected roles. Within each position: measures how unusual a player is for that role. Both use all covered leagues, 900+ positional minutes and at least 10 finite peers per metric; candidate filters do not alter peers.')
    try: options=common_metrics(raw,selected,season)
    except ValueError as e: st.warning(str(e)); return
    if not options: st.info('No shared finite metrics across these roles.'); return
    labels=lambda m: f'{metric_name(m)} · {METRICS[m][0].replace("_"," ")}'
    defaults=[m for m in ('xa_p90','key_passes_p90','big_chances_created_p90','progressive_passes_p90') if m in options]
    defaults+= [m for m in options if m not in defaults]
    mode=st.radio('Search mode',['Statistical leaderboard','Custom recruitment criteria','Weighted recruitment fit'],index=2,horizontal=True,key='multi_mode')
    weighted=mode=='Weighted recruitment fit'; criteria=[]; preferences=[]; fit=False
    if mode!='Statistical leaderboard':
        n=st.number_input('Number of mandatory requirements',0 if weighted else 1,min(8,len(options)),0 if weighted else 1,key=ctx+'_requirements_'+str(weighted))
        for i in range(int(n)):
            a,b,c=st.columns([3,2,1]); m=a.selectbox(f'Requirement {i+1}',options,index=options.index(defaults[i]),format_func=labels,key=ctx+f'_req_{i}')
            d=b.selectbox('Direction',['highest','lowest'],index=int(METRICS[m][1]=='lower'),key=ctx+f'_reqdir_{i}_{m}')
            pct=c.number_input('Top/bottom %',1,100,20,key=ctx+f'_reqpct_{i}'); criteria.append(Criterion(m,d,pct))
        if not weighted: fit=st.radio('Rank matches by',['Mean directional percentile','Selected statistic'],horizontal=True,key='multi_fit')=='Mean directional percentile'
    if weighted:
        st.subheader('Weighted preferences')
        chosen=st.multiselect('Preference metrics',options,default=defaults[:3],max_selections=8,format_func=labels,key=ctx+'_preferences')
        if not chosen: st.info('Choose at least one weighted metric.'); return
        for m in chosen:
            a,b,c=st.columns([3,2,2]); a.write(metric_name(m))
            d=b.selectbox('Preference direction',['highest','lowest','target'],index=int(METRICS[m][1]=='lower'),key=ctx+'_prefdir_'+m)
            w=c.slider('Importance',1,10,5,key=ctx+'_weight_'+m)
            lo,hi=st.slider('Desired percentile range',0,100,(40,60),key=ctx+'_range_'+m) if d=='target' else (40,60)
            preferences.append(Preference(m,d,w,lo,hi))
        total=sum(p.weight for p in preferences)
        st.caption('Normalized weights: '+' · '.join(f'{metric_name(p.metric)} {100*p.weight/total:.1f}%' for p in preferences))
    metric=st.selectbox('Additional statistic to display' if fit or weighted else 'Ranking statistic',options,index=options.index(defaults[0]),format_func=labels,key=ctx+'_rank')
    direction=st.radio('Ranking direction',['highest','lowest'],index=int(METRICS[metric][1]=='lower'),horizontal=True,disabled=fit or weighted,key=ctx+'_rankdir_'+metric)
    if any(METRICS[m][0]=='season totals' for m in [metric]+[p.metric for p in preferences]+[c.metric for c in criteria]): st.caption('Season totals favor longer playing time; consider per-90 statistics instead.')
    try:
        results,audit=search_multi_role(raw,profiles,roles=selected,season=season,metric=metric,direction=direction,criteria=criteria,preferences=preferences,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,rank_by_fit=fit,benchmark='pooled' if pooled else 'within_position')
    except ValueError as e: st.warning(str(e)); return
    a,b,c=st.columns(3); a.metric('Candidate profiles',audit['candidates']); b.metric('Matching profiles',audit['matching_profiles']); c.metric('Ranked population',audit['ranked_population'])
    if weighted: st.caption(f"{audit['missing_weighted']} otherwise eligible profiles excluded for missing weighted percentile evidence.")
    with st.expander('Benchmark details'):
        st.write(f"{audit['benchmark_profiles']:,} qualifying positional peer profiles before per-metric missingness.")
        st.dataframe([{'Metric':metric_name(m),'Benchmark':r,'Finite peers':n,'Sufficient':n>=10} for m,counts in audit['peer_counts'].items() for r,n in counts.items()],hide_index=True,width='stretch')
    if results.empty: st.info('No profiles match. Try relaxing filters or requirements.'); return
    table=results[['rank','player','profile_last_team',ROLE,'comp','minutes']].copy().rename(columns={'rank':'Rank','player':'Player','profile_last_team':'Club',ROLE:'Recorded position','comp':'Competition','minutes':'Minutes'})
    table['Competition']=table.Competition.map(league_label); table['Age']=results.apply(age_label,axis=1); table['Sample']=results.minutes.map(sample_label)
    if weighted: table['Recruitment fit (0–100)']=results.weighted_fit.round(1)
    elif criteria: table['Criteria fit']=results.criteria_fit.round(1)
    for m in dict.fromkeys([metric]+[c.metric for c in criteria]+[p.metric for p in preferences]):
        table[metric_name(m)]=results[m].round(3); table[metric_name(m)+' · percentile']=results['pct__'+m].round(1)
    st.dataframe(table,hide_index=True,width='stretch')
    st.caption('Fit is a descriptive score for your preferences, not player ability or a similarity distance. Within-position scores compare relative standing, not equal absolute output.')
    from src.scoutiq_shadow_quick_add_ui import batch_add_button
    batch_add_button(results, 'multi_role_recruitment')
    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}
    key=st.selectbox('Inspect or shortlist a result',list(lookup),index=None,format_func=lookup.__getitem__,key=ctx+'_result')
    if key is not None:
        row=next(r for _,r in results.iterrows() if profile_key(r)==key)
        if weighted:
            st.subheader('Recruitment fit explanation')
            st.dataframe([{'Metric':metric_name(p.metric),'Percentile':round(row['pct__'+p.metric],1),'Weight (%)':round(100*p.weight/total,1),'Utility':round(row['utility__'+p.metric],1),'Contribution':round(row['contribution__'+p.metric],2)} for p in preferences],hide_index=True,width='stretch')
        a,b=st.columns(2)
        with a: st.button('Open player profile',on_click=open_profile,args=(key,),key='multi_open')
        with b: save_profile_button(row,'multi_save')
    st.caption('Saved search templates currently support Single position mode; cross-position saved configurations are not yet supported.')
