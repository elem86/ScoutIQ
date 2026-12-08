"""Scout-reviewed natural-language search on top of the existing recruitment engine."""
import hashlib
import json
import pandas as pd
import streamlit as st
from src.scoutiq_recruitment_assistant import (ROLES, GROUPS, DEFAULT_LOW, DEFAULT_REQUIRED_PERCENT, offline_plan, validate_plan, run_plan)
from src.scoutiq_criteria_search import METRICS, available_metrics
from src.scoutiq_recruitment_vocabulary import METRIC_TERMS
from src.scoutiq_recruitment_context import ROLE_EXAMPLES
from src.scoutiq_criteria_ui import metric_name
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_nine_role_app_support import profile_key, profile_label, league_label, season_label, age_label, sample_label
from src.scoutiq_shadow_quick_add_ui import batch_add_button

_PREFIX='nlrecruit_'
EXAMPLES=(
 'Midfielder who sits deep and have accurate long balls.',
 'Midfielder who plays between the lines and creates chances.',
 'I need a winger with high goal contribution and dribbling rate.',
 'Find a central midfielder under 23 with excellent progressive passing and chance creation, at least 1,500 minutes.',
 'Find a striker in Serie A, 2025/26, under 25, top 20% non-penalty xG and good link-up passing.',
 'Looking for a central defender with good interception and headers won rate.',
 'Find a centre-back with aerial success, interceptions and few errors leading to goals, at least 900 minutes.',
 'Find a goalkeeper with strong shot stopping and accurate long passing, at least 1,800 minutes.',
 'Find a young ball-playing defender in the latest recorded season with aerial dominance.',
 'Find a target man with good link-up play and non-penalty xG.',
)

def _season_label(code, labels):
    return labels.get(code,str(code)) if code is not None else 'Choose season…'


def _fingerprint(plan, exclude):
    return hashlib.sha256(json.dumps([plan,exclude],sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def _editor(draft, revision, roles, seasons, league_labels, metric_labels, raw, season_labels):
    k=_PREFIX+str(revision)+'_'
    a,b=st.columns(2)
    role_options=[None,*roles]; season_options=[None,*seasons]
    role=a.selectbox('Recorded position',role_options,index=role_options.index(draft['role']),format_func=lambda v:v or 'Choose position…',key=k+'role')
    season=b.selectbox('Season',season_options,index=season_options.index(draft['season']),format_func=lambda v:_season_label(v,season_labels),key=k+'season')
    leagues=st.multiselect('Candidate competitions (empty = all)',list(league_labels),default=draft['leagues'],format_func=league_labels.__getitem__,key=k+'leagues')
    a,b,c=st.columns(3)
    limit_age=a.checkbox('Apply maximum season-start age',value=draft['max_age'] is not None,key=k+'age_enabled')
    age=a.number_input('Maximum age (inclusive)',min_value=15,max_value=60,value=draft['max_age'] or 22,step=1,disabled=not limit_age,key=k+'age')
    minutes=b.number_input('Minimum recorded positional minutes',min_value=1,max_value=10000,value=draft['min_minutes'],step=50,key=k+'minutes')
    count=c.number_input('Maximum results',min_value=1,max_value=100,value=draft['top_k'],step=1,key=k+'count')
    exclude=st.checkbox('Exclude players with known ended careers',value=st.session_state.get(_PREFIX+'draft_exclude',True),key=k+'exclude')
    st.caption('Age is season-start age; unknown or insufficiently bounded ages are excluded when an age limit is applied. One result per player. The search is historical, not a live availability check.')
    available=[]
    if role and season:
        try: available=available_metrics(raw,role,season)
        except (ValueError,KeyError,TypeError) as e: st.warning('Metric coverage unavailable: '+str(e))
    st.subheader('Statistical criteria and ranking preferences')
    st.caption('New metrics default to the best 20% in the selected direction. All positive requirements must be met (AND). Set Required % to 0 to rank by a metric without filtering on it. Weighted fit ranks the matching candidates. Higher numeric values are not always better.')
    n=int(st.number_input('Number of metrics',min_value=1,max_value=8,value=max(1,len(draft['features'])),step=1,key=k+'n'))
    features=[]; invalid=[]
    opts=[None,*metric_labels]
    def label(m):
        if m is None: return 'Choose metric…'
        return metric_labels[m]+(' · unavailable in selected scope' if role and season and m not in available else '')
    for i in range(n):
        old=draft['features'][i] if i<len(draft['features']) else dict(metric=None,direction='highest',weight=1,required_percent=DEFAULT_REQUIRED_PERCENT)
        a,b,c,d=st.columns([3,1.5,1,1.5])
        m=a.selectbox(f'Metric {i+1}',opts,index=opts.index(old['metric']),format_func=label,key=k+f'm_{i}')
        # A newly selected metric must inherit its own default direction, not
        # the direction of the metric previously occupying this editor row.
        initial_direction=old['direction'] if m==old['metric'] else ('lowest' if m in DEFAULT_LOW else 'highest')
        direction=b.selectbox(f'Direction {i+1}',['highest','lowest'],index=int(initial_direction=='lowest'),key=k+f'd_{i}_{m}')
        weight=c.number_input(f'Weight {i+1}',min_value=1.,max_value=10.,value=float(old['weight']),step=1.,key=k+f'w_{i}')
        p=d.number_input(f'Required % {i+1}',min_value=0,max_value=100,value=int(old['required_percent']),step=5,key=k+f'p_{i}')
        if m is None: invalid.append(f'Choose metric {i+1}.')
        elif role and season and m not in available: invalid.append(f'{metric_labels[m]} is unavailable in the selected role/season.')
        if m is not None: features.append(dict(metric=m,direction=direction,weight=float(weight),required_percent=int(p)))
    if not role or not season: invalid.append('Choose a recorded position and season.')
    if len({f['metric'] for f in features})!=len(features): invalid.append('Select each statistical metric only once.')
    plan=dict(role=role,season=season,leagues=leagues,max_age=int(age) if limit_age else None,min_minutes=int(minutes),top_k=int(count),features=features,warnings=[])
    return plan,available,exclude,invalid


def assistant_page(profiles, raw, open_profile, save_profile_button):
    st.title('Natural-language recruitment assistant')
    st.caption('Describe your recruitment requirements. Review and edit the interpreted search before ScoutIQ calculates candidates with its existing statistical engine.')
    if raw is None or profiles.empty:
        st.warning('The local recorded-position catalogue is unavailable. Restore the source artifacts first.'); return
    roles=[r for r in ROLES if r in set(profiles[ROLE].dropna().astype(str))]
    seasons=sorted(profiles.season.dropna().astype(str).unique(),reverse=True)
    if not roles or not seasons:
        st.info('No searchable roles or seasons.'); return
    leagues={str(c):league_label(c) for c in sorted(profiles.comp.dropna().unique())}
    season_labels={str(s):season_label(int(y)) for s,y in profiles[['season','season_start']].dropna().drop_duplicates().itertuples(index=False,name=None)}
    metrics={m:metric_name(m) for m in METRICS}
    for m,label in [('goal_assists_p90','Goals + assists / 90'),('goal_assists','Goals + assists (season total)')]:
        if m in metrics: metrics[m]=label
    st.caption('Fully offline football-language interpreter. No Ollama, API, model download or internet connection is needed. Review all proposed filters before searching.')
    with st.expander('Example queries and follow-up commands'):
        for example in EXAMPLES: st.write(example)
        st.write('Follow-ups: Increase the minimum minutes to 1,800; include the Bundesliga; remove key passes; prioritise progressive passing; no age limit; all leagues.')
        st.caption('One recorded position and season per search. Descriptive phrases map to editable event-based proxies, not direct assessments of ability.')
    with st.expander('Supported football terminology (searchable reference)'):
        st.caption('The interpreter accepts natural phrases; these are examples, not required exact wording. Unqualified output normally uses per-90 rates. Explicit totals are different. Bare dribbling rate is interpreted as success percentage, not volume; check the proposed metric.')
        term=st.text_input('Filter terminology or statistic',key=_PREFIX+'glossary_filter').strip().lower()
        glossary=[]
        for m,phrases in METRIC_TERMS.items():
            if m not in metrics: continue
            matching=[p for p in phrases if term in p.lower()] if term else list(phrases[:5])
            if term and not matching and term not in metrics[m].lower(): continue
            glossary.append({'Statistic':metrics[m],'Example phrases':'; '.join(matching or phrases[:5])})
        # Show broad concept mappings as well as individual metric vocabulary.
        grouped={}
        for phrase, ids in GROUPS.items():
            if all(m in metrics for m in ids): grouped.setdefault(ids,[]).append(phrase)
        for ids, phrases in grouped.items():
            proxy_label='; '.join(('Lower ' if m in DEFAULT_LOW else 'Higher ')+metrics[m] for m in ids)
            matching=[p for p in phrases if term in p.lower()] if term else phrases[:5]
            if matching or (term and term in proxy_label.lower()):
                glossary.append({'Statistic':'Attribute proxies: '+proxy_label,'Example phrases':'; '.join(matching or phrases[:5])})
        for role,phrases in ROLE_EXAMPLES:
            if not term or term in role.lower() or term in phrases.lower(): glossary.append({'Statistic':role+' (suggested role)','Example phrases':phrases})
        if glossary: st.dataframe(glossary,hide_index=True,width='stretch')
        else: st.info('No matching glossary examples. Try a related word, or choose a statistic manually.')
    prior=st.session_state.get(_PREFIX+'edited')
    follow=st.checkbox('Refine the last valid edited search',value=False,disabled=not prior,key=_PREFIX+'follow_offline')
    if not prior: follow=False
    query=st.text_area('What type of player are you looking for?',height=130,max_chars=2000,placeholder=EXAMPLES[0],key=_PREFIX+'query')
    a,b=st.columns(2)
    interpret=a.button('Interpret recruitment request',type='primary',disabled=not query.strip(),key=_PREFIX+'interpret')
    manual=b.button('Start with manual settings',key=_PREFIX+'manual')
    if interpret or manual:
        try:
            if manual:
                draft=dict(role=None,season=None,leagues=[],max_age=None,min_minutes=900,top_k=20,features=[],warnings=['Manual setup; choose all required settings.'])
            else: draft=offline_plan(query,roles,seasons,leagues,metrics,previous=prior if follow else None)
            validate_plan(draft,roles,seasons,leagues,metrics)
            st.session_state[_PREFIX+'draft']=draft
            old_queries=st.session_state.get(_PREFIX+'query_history',[]) if follow and not manual else []
            st.session_state[_PREFIX+'query_history']=(old_queries+[query if not manual else 'Manual setup'])[-10:]
            st.session_state[_PREFIX+'draft_query']=query if not manual else 'Manual setup'
            st.session_state[_PREFIX+'draft_exclude']=st.session_state.get(_PREFIX+'edited_exclude',True) if follow and not manual else True
            st.session_state[_PREFIX+'revision']=st.session_state.get(_PREFIX+'revision',0)+1
            st.session_state.pop(_PREFIX+'results',None)
        except Exception as e:
            st.error(f'Unable to interpret the request ({type(e).__name__}): {str(e)[:350]}. Try a more explicit football phrase, or use manual settings. The previous draft has not been replaced.')
    draft=st.session_state.get(_PREFIX+'draft')
    if not draft: return
    # Catalogue may have been reloaded; fail closed rather than reusing a stale plan.
    try: validate_plan(draft,roles,seasons,leagues,metrics)
    except ValueError:
        st.warning('The previous plan is incompatible with the loaded catalogue. Interpret the query again.'); return
    st.subheader('Review interpreted search')
    st.write('Interpreted request:',st.session_state.get(_PREFIX+'draft_query',''))
    history=st.session_state.get(_PREFIX+'query_history',[])
    if len(history)>1:
        with st.expander('Earlier requests in this search'):
            for i,entry in enumerate(history[:-1],1): st.write(f'{i}. {entry}')
    # Routine scope defaults are context, not failures; retain all interpretation
    # notes and keep unresolved or unsupported requirements prominent.
    routine_prefixes=('Select the intended recorded season.', 'All covered competitions proposed;',
                      'Default minimum is 900', 'Review the full request',
                      'Follow-up keeps unmentioned settings')
    routine=[w for w in draft['warnings'] if w.startswith(routine_prefixes)]
    important=[w for w in draft['warnings'] if not w.startswith(routine_prefixes)]
    if important: st.warning('\n\n'.join(important))
    if routine: st.caption(' '.join(routine))
    if draft['features']:
        st.caption('Recognized statistics: '+ '; '.join(metrics[f['metric']]+' ('+f['direction']+')' for f in draft['features']))
    st.caption('Confirm that all requested conditions are represented. The interpreter can misunderstand a phrase or omit a condition; unsupported requirements must be checked outside ScoutIQ. No player is selected by the interpreter.')
    plan,available,exclude,invalid=_editor(draft,st.session_state.get(_PREFIX+'revision',0),roles,seasons,leagues,metrics,raw,season_labels)
    if invalid:
        for reason in invalid: st.warning(reason)
        return
    try: validate_plan(plan,roles,seasons,leagues,metrics)
    except ValueError as e: st.warning(str(e)); return
    st.session_state[_PREFIX+'edited']=plan
    st.session_state[_PREFIX+'edited_exclude']=exclude
    sig=_fingerprint(plan,exclude)
    if st.button('Approve criteria and search players',type='primary',key=_PREFIX+'execute'):
        st.session_state.pop(_PREFIX+'results',None)
        try:
            with st.spinner('Calculating validated statistical search…'):
                results,audit=run_plan(plan,raw,profiles,available,exclude_ended=exclude)
            st.session_state[_PREFIX+'results']=(sig,results,audit)
        except (ValueError,KeyError,TypeError,RuntimeError) as e:
            st.error('Search failed: '+str(e)); return
    saved=st.session_state.get(_PREFIX+'results')
    if not saved or saved[0]!=sig:
        st.info('Approve the current settings to calculate results. Edited criteria invalidate previous results.'); return
    _,results,audit=saved
    st.subheader('Recruitment results')
    a,b,c=st.columns(3)
    a.metric('Candidate profiles',audit['candidates']); b.metric('Mandatory matches',audit['required_matches']); c.metric('Ranked population',audit['ranked_population'])
    st.caption(f"{audit['missing_weighted']} profiles lacked complete weighted evidence. Benchmarks use the same role and season, all covered competitions, and 900+ minutes. At least ten valid peers per metric are required.")
    with st.expander('Benchmark peer counts'):
        st.dataframe([{'Statistic':metrics[m],'Valid peers':n} for m,n in audit['peer_counts'].items()],hide_index=True,width='stretch')
    if results.empty:
        st.info('No candidates satisfy the approved criteria and evidence requirements. Edit the settings; filters are never automatically relaxed.'); return
    table=results[['rank','player','profile_last_team','comp','minutes']].copy().rename(columns={'rank':'Rank','player':'Player','profile_last_team':'Club','comp':'Competition','minutes':'Minutes'})
    table['Competition']=table.Competition.map(league_label)
    table['Age']=results.apply(age_label,axis=1)
    table['Recruitment fit (0–100)']=results.weighted_fit.round(1)
    table['Sample']=results.minutes.map(sample_label)
    for f in plan['features']:
        m=f['metric']; table[metrics[m]]=results[m].round(3); table[metrics[m]+' · numeric percentile']=results['pct__'+m].round(1)
    st.dataframe(table,hide_index=True,width='stretch')
    st.caption('Fit is the weighted average of directional percentile utilities, not player ability, an AI prediction or a guarantee of suitability.')
    st.download_button('Download recruitment results (CSV, private)',table.to_csv(index=False).encode('utf-8'),file_name='scoutiq_recruitment_assistant_results.csv',mime='text/csv',key=_PREFIX+'csv')
    batch_add_button(results,_PREFIX+'batch_'+sig)
    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}
    chosen=st.selectbox('Inspect a candidate',list(lookup),index=None,format_func=lookup.__getitem__,key=_PREFIX+'chosen_'+sig)
    if chosen is not None:
        row=next(r for _,r in results.iterrows() if profile_key(r)==chosen)
        st.write('Why this candidate ranked here')
        total=sum(f['weight'] for f in plan['features'])
        st.dataframe([{'Metric':metrics[f['metric']],'Value':round(float(row[f['metric']]),3),'Numeric percentile':round(float(row['pct__'+f['metric']]),1),'Direction':f['direction'],'Weight (%)':round(f['weight']/total*100,1),'Preference utility':round(float(row['utility__'+f['metric']]),1),'Contribution (points)':round(float(row['contribution__'+f['metric']]),2)} for f in plan['features']],hide_index=True,width='stretch')
        a,b=st.columns(2)
        with a: st.button('Open player profile',on_click=open_profile,args=(chosen,),key=_PREFIX+'profile_'+sig)
        with b: save_profile_button(row,_PREFIX+'save_'+sig)
    st.caption('Local research use only. Source licensing remains unresolved; do not publish or commit player-level exports.')
