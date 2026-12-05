"""Recruitment Search page, separate from the validated similarity engine."""
import streamlit as st
from src.scoutiq_criteria_search import METRICS, Criterion, available_metrics, search_profiles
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
    mode=st.radio('Search mode',['Statistical leaderboard','Custom recruitment criteria'],horizontal=True,key='criteria_mode')
    context=f'{role}_{season}'
    def label(m): return f'{metric_name(m)} · {METRICS[m][0].replace("_"," ")}'
    default=next((m for m in ('progressive_passes_p90','saves_p90','xg_p90') if m in options),options[0])
    criteria=[]
    if mode=='Custom recruitment criteria':
        st.subheader('Required statistical characteristics')
        st.caption('All requirements must be met (AND). Choose highest or lowest numeric values explicitly; a high percentile is not always better.')
        count=st.number_input('Number of requirements',min_value=1,max_value=8,value=2,key='criteria_count')
        for i in range(int(count)):
            l,m,r=st.columns([3,2,1])
            feature=l.selectbox(f'Requirement {i+1} metric',options,index=(options.index(default)+i)%len(options),format_func=label,key=f'criterion_metric_{context}_{i}')
            direction=m.selectbox('Direction',['highest','lowest'],index=int(METRICS[feature][1]=='lower'),key=f'criterion_dir_{context}_{i}_{feature}')
            pct=r.number_input('Top/bottom %',min_value=1,max_value=100,value=10,step=5,key=f'criterion_pct_{context}_{i}')
            criteria.append(Criterion(feature,direction,pct))
        fit=st.radio('Rank matching players by',['Mean directional percentile','Selected statistic'],horizontal=True,key='criteria_order')=='Mean directional percentile'
    else: fit=False
    metric=st.selectbox('Ranking statistic' if not fit else 'Additional statistic to display',options,index=options.index(default),format_func=label,key=f'criteria_rank_{context}')
    direction=st.radio('Ranking direction',['highest','lowest'],index=int(METRICS[metric][1]=='lower'),horizontal=True,key=f'criteria_rank_direction_{context}_{metric}',disabled=fit)
    st.caption('Percentiles: same position and season, all five covered leagues, 900+ positional minutes; at least 10 finite peers per metric. Candidate age, league and minute filters do not change this benchmark. Midrank ties can change how many players qualify; missing values never qualify for a requirement.')
    if fit: st.caption('Mean directional percentile is an equal-weight descriptive ranking of your requirements, not a validated ability score or similarity distance.')
    if any(METRICS[c.metric][0]=='season totals' for c in criteria) or METRICS[metric][0]=='season totals': st.caption('Totals favor players with more minutes. Use per-90 rates to compare different playing-time samples.')
    results, audit=search_profiles(raw,profiles,role=role,season=season,metric=metric,direction=direction,criteria=criteria,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,rank_by_fit=fit)
    a,b,c=st.columns(3)
    a.metric('Candidate profiles',f"{audit['candidates']:,}")
    b.metric('Matching profiles',f"{audit['matching_profiles']:,}")
    c.metric('Ranked population',f"{audit['ranked_population']:,}")
    with st.expander('Benchmark details'):
        st.write(f"{audit['benchmark_profiles']:,} positional profiles with 900+ minutes before per-metric missingness.")
        for m,n in audit['peer_counts'].items(): st.write(f'{metric_name(m)}: {n:,} finite peers'+(' — insufficient benchmark' if n<10 else ''))
    if results.empty:
        st.info('No profiles meet these requirements. Try relaxing the percentile thresholds, choosing different metrics or reducing candidate restrictions.'); return
    table=results[['rank','player','profile_last_team','comp','minutes']].copy().rename(columns={'rank':'Rank','player':'Player','profile_last_team':'Club','comp':'Competition','minutes':'Minutes'})
    table['Competition']=table.Competition.map(league_label)
    table['Age']=results.apply(age_label,axis=1)
    table['Sample']=results.minutes.map(sample_label)
    if criteria: table['Criteria fit']=results.criteria_fit.round(1)
    for m in dict.fromkeys([metric]+[c.metric for c in criteria]):
        table[metric_name(m)]=results[m].round(3)
        table[metric_name(m)+' · percentile']=results['pct__'+m].round(1)
    st.dataframe(table,hide_index=True,width='stretch')
    st.caption('Low-minute rates can be volatile. Percentiles are numeric ranks, not ability grades. Recruitment results may include profiles without an ML archetype.')
    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}
    chosen=st.selectbox('Inspect or shortlist a result',list(lookup),format_func=lookup.__getitem__,key='criteria_result',index=None,placeholder='Choose a player')
    if chosen is not None:
        row=next(r for _,r in results.iterrows() if profile_key(r)==chosen)
        a,b=st.columns(2)
        with a: st.button('Open player profile',on_click=open_profile,args=(chosen,),key='criteria_open')
        with b: save_profile_button(row,'criteria_save')
