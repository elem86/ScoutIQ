"""Recruitment Search page, separate from the validated similarity engine."""
import streamlit as st
from src.scoutiq_criteria_search import METRICS, Criterion, available_metrics
from src.scoutiq_weighted_search import search_profiles
from src.scoutiq_recruitment_weights import Preference
from src.scoutiq_recruitment_templates import capture_settings
from src.scoutiq_recruitment_templates_ui import template_panel, save_panel
from src.scoutiq_multi_role_ui import multi_role_page
from src.scoutiq_nine_role_app_support import profile_key, profile_label, feature_label, league_label, season_label, age_label, sample_label
from src.scoutiq_nine_role_similarity import ROLE


def metric_name(m):
    if m=='goal_assists_p90': return 'Goals + assists / 90'
    if m=='goal_assists': return 'Goals + assists (total)'
    if m in ('goals','assists','xg','xa'): return {'goals':'Goals','assists':'Assists','xg':'xG','xa':'xA'}[m]+' (total)'
    return feature_label(m)


def recruitment_criteria_page(profiles, raw, open_profile, save_profile_button):
    st.title('Recruitment search')
    st.caption('Discover players by statistical performance, without choosing a reference player. All recorded positions are eligible for descriptive scouting.')
    if raw is None or profiles.empty:
        st.warning('Full recorded-position data is unavailable. Restore local feature artifacts to use this page.'); return
    scope=st.radio('Position scope',['Single position','Multiple positions'],horizontal=True,key='recruitment_position_scope')
    if scope=='Multiple positions':
        multi_role_page(profiles,raw,open_profile,save_profile_button,metric_name)
        return
    saved_search_rows=template_panel(profiles,raw)
    a,b,c=st.columns(3)
    role=a.selectbox('Position',sorted(profiles[ROLE].unique()),key='criteria_role')
    years=sorted(profiles.loc[profiles[ROLE].eq(role),'season_start'].unique(),reverse=True)
    year=b.selectbox('Season',years,format_func=season_label,key='criteria_year')
    season=str(profiles.loc[profiles.season_start.eq(year),'season'].iloc[0])
    top=c.selectbox('Results',[10,20,50,100],index=1,key='criteria_limit')
    leagues=sorted(profiles.comp.unique())
    leagues=st.multiselect('Candidate competitions',leagues,default=leagues,format_func=league_label,key='criteria_leagues')
    a,b,c=st.columns(3)
    mins=a.number_input('Minimum positional minutes',min_value=1,value=900,step=50,key='criteria_mins')
    age=b.checkbox('Limit season-start age',key='criteria_age_enabled')
    max_age=b.number_input('Maximum age',min_value=15,max_value=50,value=23,key='criteria_age',disabled=not age) if age else None
    exclude=c.checkbox('Exclude known ended careers',value=True,key='criteria_exclude')
    distinct=c.checkbox('One result per player',value=True,key='criteria_distinct')
    if age: st.caption('Age filter requires an accepted age or an estimated upper bound at or below the limit; unknown ages are excluded.')
    options=available_metrics(raw,role,season)
    if not options: st.info('No finite statistics are available in this position and season.'); return
    mode=st.radio('Search mode',['Statistical leaderboard','Custom recruitment criteria','Weighted recruitment fit'],horizontal=True,key='criteria_mode')
    context=f'{role}_{season}'
    def label(m): return f'{metric_name(m)} · {METRICS[m][0].replace("_"," ")}'
    default=next((m for m in ('progressive_passes_p90','saves_p90','xg_p90') if m in options),options[0])
    criteria=[]; preferences=[]
    weighted=mode=='Weighted recruitment fit'
    if mode=='Custom recruitment criteria' or weighted:
        st.subheader('Required statistical characteristics')
        st.caption('All requirements must be met (AND). Choose highest or lowest numeric values explicitly; a high percentile is not always better.')
        count=st.number_input('Number of requirements',min_value=0 if weighted else 1,max_value=8,value=0 if weighted else 2,key='weighted_required_count' if weighted else 'criteria_count')
        for i in range(int(count)):
            l,m,r=st.columns([3,2,1])
            feature=l.selectbox(f'Requirement {i+1} metric',options,index=(options.index(default)+i)%len(options),format_func=label,key=f'criterion_metric_{context}_{i}')
            direction=m.selectbox('Direction',['highest','lowest'],index=int(METRICS[feature][1]=='lower'),key=f'criterion_dir_{context}_{i}_{feature}')
            pct=r.number_input('Top/bottom %',min_value=1,max_value=100,value=10,step=5,key=f'criterion_pct_{context}_{i}')
            criteria.append(Criterion(feature,direction,pct))
        fit=False if weighted else st.radio('Rank matching players by',['Mean directional percentile','Selected statistic'],horizontal=True,key='criteria_order')=='Mean directional percentile'
    else: fit=False
    if weighted:
        st.subheader('Weighted preferences')
        st.caption('Requirements above are mandatory. Preferences rank the remaining candidates. Importance is relative and normalized automatically. Choose direction explicitly; event volume is not ability.')
        n=st.number_input('Number of weighted metrics',min_value=1,max_value=min(8,len(options)),value=min(3,len(options)),key=f'weighted_count_{context}')
        for i in range(int(n)):
            a,b,c=st.columns([3,2,2])
            feature=a.selectbox(f'Preference {i+1}',options,index=(options.index(default)+i)%len(options),format_func=label,key=f'weighted_metric_{context}_{i}')
            pref=b.selectbox('Preference direction',['highest','lowest','target'],index=int(METRICS[feature][1]=='lower'),format_func=lambda x: {'highest':'Higher percentile','lowest':'Lower percentile','target':'Target range'}[x],key=f'weighted_direction_{context}_{i}_{feature}')
            weight=c.slider('Importance',1,10,5,key=f'weighted_importance_{context}_{i}')
            lo,hi=st.slider('Desired percentile range',0,100,(40,60),key=f'weighted_range_{context}_{i}') if pref=='target' else (40,60)
            preferences.append(Preference(feature,pref,weight,lo,hi))
        if len({p.metric for p in preferences})!=len(preferences):
            st.warning('Choose a different statistic for each weighted preference.'); return
        total=sum(p.weight for p in preferences)
        st.write('Normalized importance: '+ ' · '.join(f'{metric_name(p.metric)} {100*p.weight/total:.1f}%' for p in preferences))
        st.caption('All weighted metrics must have valid evidence. Target-range utility is 100 inside the range and loses one point per percentile point outside it. Missing evidence is not scored as zero.')
    metric=st.selectbox('Ranking statistic' if not (fit or weighted) else 'Additional statistic to display' ,options,index=options.index(default),format_func=label,key=f'criteria_rank_{context}')
    direction=st.radio('Ranking direction',['highest','lowest'],index=int(METRICS[metric][1]=='lower'),horizontal=True,key=f'criteria_rank_direction_{context}_{metric}',disabled=fit or weighted)
    st.caption('Percentiles: same position and season, all five covered leagues, 900+ positional minutes; at least 10 finite peers per metric. Candidate age, league and minute filters do not change this benchmark. Midrank ties can change how many players qualify; missing values never qualify for a requirement.')
    if fit: st.caption('Mean directional percentile is an equal-weight descriptive ranking of your requirements, not a validated ability score or similarity distance.')
    if any(METRICS[c.metric][0]=='season totals' for c in criteria) or any(METRICS[p.metric][0]=='season totals' for p in preferences) or METRICS[metric][0]=='season totals': st.caption('Totals favor players with more minutes. Use per-90 rates to compare different playing-time samples.')
    if saved_search_rows is not None:
        settings=capture_settings(role=role,season=season,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,mode=mode,criteria=criteria,preferences=preferences,metric=metric,direction=direction,rank_by_fit=fit)
        save_panel(settings,saved_search_rows)
    results, audit=search_profiles(raw,profiles,role=role,season=season,metric=metric,direction=direction,criteria=criteria,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,rank_by_fit=fit,preferences=preferences)
    a,b,c=st.columns(3)
    a.metric('Candidate profiles',f"{audit['candidates']:,}")
    b.metric('Matching profiles',f"{audit['matching_profiles']:,}")
    c.metric('Ranked population',f"{audit['ranked_population']:,}")
    if weighted: st.caption(f"{audit['required_matches']:,} profiles meet all mandatory requirements; {audit['missing_weighted']:,} excluded because weighted percentile evidence is incomplete.")
    with st.expander('Benchmark details'):
        st.write(f"{audit['benchmark_profiles']:,} positional profiles with 900+ minutes before per-metric missingness.")
        for m,n in audit['peer_counts'].items(): st.write(f'{metric_name(m)}: {n:,} finite peers'+(' — insufficient benchmark' if n<10 else ''))
    if results.empty:
        st.info('No profiles meet these requirements. Try relaxing the percentile thresholds, choosing different metrics or reducing candidate restrictions.'); return
    table=results[['rank','player','profile_last_team','comp','minutes']].copy().rename(columns={'rank':'Rank','player':'Player','profile_last_team':'Club','comp':'Competition','minutes':'Minutes'})
    table['Competition']=table.Competition.map(league_label)
    table['Age']=results.apply(age_label,axis=1)
    table['Sample']=results.minutes.map(sample_label)
    if weighted: table['Recruitment fit (0–100)']=results.weighted_fit.round(1)
    if criteria and not weighted: table['Criteria fit']=results.criteria_fit.round(1)
    for m in dict.fromkeys([metric]+[c.metric for c in criteria]+[p.metric for p in preferences]):
        table[metric_name(m)]=results[m].round(3)
        table[metric_name(m)+' · percentile']=results['pct__'+m].round(1)
    st.dataframe(table,hide_index=True,width='stretch')
    st.caption('Low-minute rates can be volatile. Percentiles are numeric ranks, not ability grades. Recruitment results may include profiles without an ML archetype.')
    from src.scoutiq_shadow_quick_add_ui import batch_add_button
    batch_add_button(results, 'single_role_recruitment')
    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}
    chosen=st.selectbox('Inspect or shortlist a result',list(lookup),format_func=lookup.__getitem__,key='criteria_result',index=None,placeholder='Choose a player')
    if chosen is not None:
        row=next(r for _,r in results.iterrows() if profile_key(r)==chosen)
        if weighted:
            st.subheader('Recruitment fit explanation')
            st.metric('Recruitment fit (0–100)',f'{row.weighted_fit:.1f}')
            total=sum(p.weight for p in preferences)
            st.dataframe([{'Metric':metric_name(p.metric),'Preference':p.direction if p.direction!='target' else f'{p.low:g}–{p.high:g}', 'Weight (%)':round(100*p.weight/total,1),'Percentile':round(row['pct__'+p.metric],1),'Preference utility':round(row['utility__'+p.metric],1),'Contribution (points)':round(row['contribution__'+p.metric],2)} for p in preferences],hide_index=True,width='stretch')
            st.caption('Contributions add to the fit score before rounding. The score is relative to your selected criteria, not a probability, ability grade or similarity distance.')
        a,b=st.columns(2)
        with a: st.button('Open player profile',on_click=open_profile,args=(chosen,),key='criteria_open')
        with b: save_profile_button(row,'criteria_save')
