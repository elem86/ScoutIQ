"""Additive Streamlit comparison mode; existing pair workflow remains unchanged."""
import pandas as pd
import streamlit as st
from src.scoutiq_advanced_comparison import (
    GROUP_SELECTION, MODE_KEY, PAIR_MODE, GROUP_MODE, validate_group,
    consume_comparison_request, aligned_metrics, shared_tables, wide_table,
    unique_names, differences, league_raw, group_radar, group_bars,
)
from src.scoutiq_nine_role_app_support import (
    profile_label, resolve_display_profile, descriptive_percentiles, compare_profiles,
    league_label,
)
from src.scoutiq_watchlists import find_profile
from src.scoutiq_watchlist_navigation import COMPARE_PAIR


def comparison_mode(engine, profiles, pair_page, **helpers):
    consume_comparison_request(st.session_state, COMPARE_PAIR)
    mode = st.radio('Comparison mode', [PAIR_MODE, GROUP_MODE], horizontal=True, key=MODE_KEY)
    if mode == PAIR_MODE:
        return pair_page(engine, profiles)
    st.session_state.pop(COMPARE_PAIR, None)
    return group_page(engine, profiles, **helpers)


def group_page(engine, profiles, *, picker, raw_loader, profile_card, save_profile_button, show_table, root):
    st.title('Advanced player comparison')
    st.caption('Compare 2–5 exact recorded profiles in one position. Each uses its own season benchmark; ML eligibility is not required.')
    saved = st.session_state.get(GROUP_SELECTION)
    if saved:
        st.caption('Profiles opened from a watchlist. The saved shortlist is not modified.')
        if st.button('Choose different profiles', key='group_clear_shortlist'):
            st.session_state.pop(GROUP_SELECTION, None)
            st.rerun()
        keys = saved
        if any(find_profile(profiles,k) is None for k in keys):
            st.warning('At least one exact saved profile is no longer available. Choose different profiles.'); return
    else:
        roles = sorted(profiles.primary_position.dropna().unique())
        if not roles: st.info('No recorded roles available.'); return
        role = st.selectbox('Shared recorded position', roles, key='group_role')
        count = st.slider('Number of profiles', 2, 5, 3, key='group_count')
        mins = st.number_input('Minimum recorded minutes', min_value=1, value=1, step=50, key='group_minutes')
        selected = []
        for i in range(count):
            with st.expander(f'Select profile {i+1}', expanded=True):
                selected.append(picker(profiles, f'group_{role}_{i}', f'Profile {i+1}', role, min_minutes=mins))
        if any(k is None for k in selected):
            st.info('Select all requested profiles to compare.'); return
        keys = selected
    try: keys = validate_group(keys)
    except ValueError as exc: st.warning(str(exc)); return
    raw = raw_loader(); ml = engine.profiles()
    try:
        resolved = [resolve_display_profile(engine, ml, raw, k) for k in keys]
    except (KeyError, ValueError) as exc:
        st.warning('One or more exact profiles are unavailable. Reload verified artifacts or select different profiles.'); return
    rows, ready = zip(*resolved)
    names = unique_names(rows)
    ref = st.selectbox('Reference profile', range(len(keys)), format_func=lambda i:names[i], key='group_reference_'+repr(keys))
    benchmark = st.radio('Percentile benchmark', ['All covered leagues', 'Each profile’s own league'], horizontal=True, key='group_benchmark')
    st.caption('Same recorded position and season, peers with ≥900 positional minutes and ≥10 finite values per metric. Numeric percentile is not a quality score; league-specific ranks do not adjust for league strength.')
    if any(float(r.minutes)<900 for r in rows):
        st.warning('One or more profiles have fewer than 900 minutes. Interpret rates alongside playing time and totals.')
    for i, (r, tab) in enumerate(zip(rows, st.tabs(names))):
        with tab:
            profile_card(r)
            save_profile_button(r, f'group_save_{i}')
    tables = [descriptive_percentiles(r, raw if benchmark=='All covered leagues' else league_raw(raw,r.comp))[0] for r in rows]
    all_tables = aligned_metrics(tables)
    selected = []
    if all_tables and len(all_tables[0]):
        labels = dict(zip(all_tables[0]['Feature ID'],all_tables[0]['Feature']))
        options = list(labels)
        selected = st.multiselect('Comparison metrics', options, default=options, format_func=labels.__getitem__, key='group_metrics_'+str(keys[0][3]))
    if not selected:
        st.info('Select metrics or restore the exact-position source statistics to show descriptive comparisons.')
    chosen = aligned_metrics(tables, selected)
    shared = shared_tables(chosen)
    if shared and len(shared[0])>=3:
        st.subheader('Shared percentile charts')
        from src.scoutiq_pizza_ui import chart_style, render_pizzas
        if chart_style('group_radar') == 'Pizza':
            render_pizzas(shared,names,key='group_radar')
        else:
            fig = group_radar(shared,names)
            st.plotly_chart(fig,width='stretch',key='group_radar')
    else:
        st.caption('Radar requires at least three finite shared metric axes across all selected profiles.')
    if shared and len(shared[0]):
        st.subheader('Shared percentile bars')
        fig = group_bars(shared,names)
        st.plotly_chart(fig,width='stretch',key='group_percentile_bars')
    if selected:
        st.subheader('Raw values, percentiles and peer counts')
        show_table(wide_table(chosen,names).round(3))
        st.caption('Blank values are unavailable, not zero. The table retains metrics omitted from the shared charts.')
        metric = st.selectbox('Raw-value chart metric', selected, format_func=labels.__getitem__, key='group_raw_metric')
        import plotly.express as px
        raw_frame = pd.DataFrame({'Profile':names,'Value':[t.set_index('Feature ID').loc[metric,'Source feature value'] for t in chosen]}).dropna(subset=['Value'])
        if not raw_frame.empty:
            st.plotly_chart(px.bar(raw_frame,x='Profile',y='Value',title=labels[metric],template='plotly_dark'),width='stretch',key='group_raw_chart')
    gaps = differences(chosen,names,ref)
    st.subheader('Statistical differences from reference')
    if gaps.empty: st.caption('No selected percentile gaps of at least 15 points with sufficient evidence.')
    else: show_table(gaps.round(1))
    st.caption('Largest absolute gaps per comparison profile (up to three). These are descriptive differences, not causal findings or recommendations.')
    distances = []
    for i in range(len(keys)):
        if i==ref: continue
        distance = None
        if ready[ref] and ready[i]:
            try: distance = compare_profiles(engine, keys[ref], keys[i])[1]
            except (KeyError, ValueError): pass
        distances.append({'Profile':names[i],'RMS distance':distance})
    distances = pd.DataFrame(distances).sort_values('RMS distance',na_position='last',kind='stable')
    st.subheader('Similarity to reference')
    show_table(distances.round(4))
    st.caption('Existing validated, equal-weight standardized RMS for ML-ready pairs. Lower means more similar style, not higher quality. Custom descriptive metrics and benchmark choice do not change RMS.')
    st.subheader('Written assessments and export')
    include_written = st.checkbox('Include stored written statistical assessments', value=False, key='group_written')
    assessments = [None]*len(rows)
    if include_written:
        from src.scoutiq_written_reports_ui import written_report_panel
        for i,r in enumerate(rows):
            st.markdown('**'+names[i]+'**')
            # Each stored assessment refers to its original benchmark, not the interactive benchmark.
            assessments[i] = written_report_panel(root,r)
    st.caption('Stored assessments retain their original validated benchmarks. No runtime LLM is used. Local research only; do not distribute player-level exports.')
    if selected:
        st.download_button('Download selected comparison CSV',wide_table(chosen,names).to_csv(index=False).encode('utf-8-sig'),file_name='ScoutIQ_group_comparison.csv',mime='text/csv',key='group_csv')
    notes = st.text_area('Scout observations for comparison PDF',key='group_notes',max_chars=10000)
    from src.scoutiq_reports_ui import _download
    def build():
        from src.scoutiq_advanced_comparison_pdf import group_pdf
        from src.scoutiq_written_reports import SECTIONS
        written = [None if a is None else [(label,a.draft[name]) for name,label in SECTIONS] for a in assessments]
        return group_pdf(rows,names,chosen,ref,benchmark,gaps,distances,notes=notes,written=written if include_written else None)
    _download('advanced_group_pdf',build,'Advanced_player_comparison', (keys,ref,benchmark,tuple(selected),tuple(t.to_json() for t in chosen),distances.to_json(),notes,include_written,tuple(a.fingerprint if a else None for a in assessments)))
