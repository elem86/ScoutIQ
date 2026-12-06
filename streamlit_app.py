"""ScoutIQ local MVP. Run from the repository root with Streamlit."""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from src.scoutiq_similarity import SimilarityEngine, SearchFilters, NOTICE, LATEST_SEASON
from src.scoutiq_app_support import (age_label, season_label, profile_key, profile_label,
                                     discover, compare_profiles, display_table, league_label, feature_label,
                                     percentile_profile, raw_values, comparison_names,
                                     metric_direction, radar_figure, horizontal_figure)

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='ScoutIQ | Recruitment intelligence', page_icon='⚽', layout='wide')


@st.cache_resource(show_spinner='Verifying source fingerprints and loading the local index…')
def load_engine(root):
    return SimilarityEngine.from_project(root)


def show_table(frame):
    st.dataframe(frame, hide_index=True, width="stretch")


def picker(profiles, prefix, title, role=None, search=True):
    """Always select a complete profile key; never automatically resolve by name."""
    st.markdown(f'**{title}**')
    name = st.text_input('Player name (substring)', key=f'{prefix}_name') if search else ''
    p = discover(profiles, name=name, roles=None if role is None else [role])
    if p.empty:
        st.info('No matching profiles.')
        return None
    if len(p) > 250:
        st.caption(f'{len(p):,} profiles match. Showing the 250 most recent/highest-minute profiles; narrow by player name to find others.')
    p = p.head(250)
    options = {profile_key(r): profile_label(r) for _, r in p.iterrows()}
    return st.selectbox('Select historical profile', options=list(options), index=None,
                        format_func=options.__getitem__, key=f'{prefix}_key',
                        placeholder='Choose a player, club and season')


def profile_card(row):
    with st.container(border=True):
        st.subheader(str(row.player))
        st.caption(f'{row.profile_last_team} · {league_label(row.comp)} · {season_label(row.season_start)}')
        st.write(f'**{row.primary_position}**')
        st.caption(f'Archetype: {row.archetype}')
        st.caption('Archetype describes a historical cluster, not every individual metric.')
        a, b = st.columns(2)
        a.metric('Minutes', f'{int(row.minutes):,}')
        age, sep, status = age_label(row).partition(' (')
        b.metric('Season-start age', age)
        if sep:
            b.caption(status.rstrip(')'))
        with st.expander('Profile metadata and warnings'):
            st.write(f'Player ID: {row.player_id} · Career status: {row.career_status}')
            st.caption('Cluster descriptions use historical model benchmarks; season-specific percentiles can differ. Borderline assignments warrant extra caution.')
            st.caption(f'Assignment warning: {row.assignment_warning} · Role shift warning: {row.role_shift_warning} · Birth-date status: {row.birth_date_status}')


@st.cache_data(show_spinner=False)
def load_raw(root):
    # Engine has already checked this source fingerprint on load/reload.
    p = Path(root) / 'data' / 'processed' / 'scoutiq_features' / 'player_season_features.parquet'
    f = pd.read_parquet(p)
    f['season'] = f.season.astype(str)
    return f.set_index(['comp','season','player_id'], verify_integrity=True)


def raw_for_ui():
    try:
        return load_raw(str(ROOT))
    except Exception:
        st.caption('Source feature values unavailable; standardized percentiles remain available.')
        return None


def radar(tables, names):
    fig = radar_figure(tables, names)
    if not fig.data:
        st.info('No benchmark cohort available for this selection.'); return
    st.plotly_chart(fig, width='stretch')


def percentile_bars(tables, names):
    if not any(t.Percentile.notna().any() for t in tables):
        st.info('No benchmark cohort available for this selection.'); return
    st.plotly_chart(horizontal_figure(tables[0].Feature, [(n,t.Percentile) for n,t in zip(names,tables)],
                    axis_title='Numeric percentile (0–100)', percentile=True), width='stretch')


def percentile_caption(row, n):
    st.caption(f'{season_label(row.season_start)} · {row.primary_position} · {n:,} eligible historical profiles (≥900 minutes, all covered competitions). Percentile is the midrank of the standardized numeric value; higher does not always mean better. Clipping can create ties. Not an ability score.')
    if row.minutes < 900:
        st.warning('Selected profile has fewer than 900 minutes; interpret its benchmark comparison cautiously.')


def full_profile(engine, profiles):
    st.title('Player profile')
    target = st.session_state.get('opened_profile')
    if target is not None:
        if st.button('Choose another player'):
            st.session_state.pop('opened_profile',None); st.rerun()
        key = target
    else:
        key = picker(profiles, 'full_profile', 'Select player')
    if key is None: return
    q = engine.reference(*key)
    profile_card(q)
    table, n = percentile_profile(engine,q)
    st.subheader('Positional statistical profile')
    percentile_caption(q,n)
    a,b = st.columns([1,1])
    with a: radar([table],[str(q.player)])
    with b: percentile_bars([table],[str(q.player)])
    table['Source feature value'] = raw_values(raw_for_ui(),q,table['Feature ID'])
    table['Percentile'] = table['Percentile'].round(1)
    table['Interpretation'] = table['Feature ID'].map(metric_direction)
    show_table(table[['Feature','Source feature value','Percentile','Interpretation']].round(3))
    with st.expander('Advanced statistics — standardized values'):
        show_table(table[['Feature','Standardized value']].round(3))
    st.caption('Source values shown only for exact registry feature matches; missing values are not imputed. Some source fields are benchmark-specific, not raw match counts.')
    st.subheader('Observed career history')
    history = discover(profiles.loc[profiles.player_id.eq(q.player_id)])
    show_table(display_table(history))
    options = {profile_key(r): profile_label(r) for _,r in history.iterrows()}
    chosen = st.selectbox('Open another historical season or competition', list(options), index=list(options).index(key),
                          format_func=options.__getitem__, key=f'history_{key[0]}_{key[1]}_{key[2]}')
    if chosen != key:
        st.button('Open selected historical profile', on_click=open_profile, args=(chosen,), key='history_open')


def open_profile(key):
    st.session_state['opened_profile'] = key
    st.session_state['nav'] = 'Player profile'


def overview(engine, profiles):
    st.title('Recruitment overview')
    st.write('Explore historical player profiles and discover statistically similar players using validated positional feature spaces.')
    a, b, c, d = st.columns(4)
    a.metric('Historical profiles', f'{engine.profile_count:,}')
    b.metric('Distinct players', f'{profiles.player_id.nunique():,}')
    c.metric('Positional groups', len(engine.roles))
    d.metric('Competitions', profiles.comp.nunique())
    left, right = st.columns(2)
    with left:
        st.subheader('Profiles by position')
        counts = profiles.primary_position.value_counts().rename_axis('Position').reset_index(name='Profiles')
        fig = px.bar(counts.sort_values('Profiles'), x='Profiles', y='Position', orientation='h', color_discrete_sequence=['#35d5ad'])
        fig.update_layout(template='plotly_dark',height=380,margin=dict(l=0,r=10,t=10,b=10),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig,width='stretch')
    with right:
        st.subheader('Profiles by season')
        counts = profiles.groupby('season_start').size().rename('Profiles')
        counts.index = counts.index.map(season_label)
        fig = px.bar(x=counts.index.tolist(), y=counts.tolist(), labels={'x':'Season','y':'Profiles'}, color_discrete_sequence=['#35d5ad'])
        fig.update_layout(template='plotly_dark', height=380,margin=dict(l=10,r=10,t=10,b=35),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig,width='stretch')
    st.subheader('Methodology')
    st.markdown('RMS distance uses equally weighted standardized features within each position. Smaller distance means a closer statistical profile. Archetypes are descriptive, not eligibility filters. The historical top-10 self-retrieval diagnostic is not a measure of scouting accuracy.')
    st.caption('Automated analytical parity passed in Notebook 14. Manual football review: informal inspection only; structured 63-pair assessment not completed.')


def explorer(engine, profiles):
    st.title('Player explorer')
    name = st.text_input('Search player name', key='explorer_name')
    a,b,c = st.columns(3)
    roles = a.multiselect('Position', list(engine.roles))
    seasons = b.multiselect('Season', sorted(profiles.season_start.unique().tolist(), reverse=True), format_func=season_label)
    leagues = c.multiselect('Competition', sorted(profiles.comp.unique().tolist()), format_func=league_label)
    mins = st.number_input('Minimum minutes', min_value=450, value=450, step=50)
    p = discover(profiles, name, roles or None, seasons or None, leagues or None, int(mins))
    st.write(f'**{len(p):,} matching historical profiles** — {p.player_id.nunique():,} distinct players')
    st.caption('Explorer includes historical and ended careers. It is not an eligibility shortlist.')
    if p.empty:
        st.info('No profiles match the selected filters.'); return
    show_table(display_table(p.head(200)))
    if len(p)>200:
        st.caption('Showing the first 200 profiles. Narrow the filters to find others.')
    key = picker(p, 'explorer_detail', 'Inspect a profile', search=False)
    if key is not None:
        q = engine.reference(*key)
        profile_card(q)
        st.button('Open full profile', on_click=open_profile, args=(key,), key='explorer_open')
        st.caption('Open the full player profile for percentiles, radar and career history.')
        with st.expander('Advanced statistics — standardized positional features'):
            vals = pd.DataFrame({'Feature':[feature_label(x) for x in engine.features(q.primary_position)],
                             'Standardized value':[float(q[x]) for x in engine.features(q.primary_position)]})
            show_table(vals.round(3))
            st.caption('Standardized values are not percentiles or ability grades. Negative is not necessarily worse; feature direction depends on the metric.')


def recruitment(engine, profiles):
    st.title('Similar players')
    st.write('Choose a reference profile, then configure the eligible candidate pool. Rankings use RMS distance within the same position.')
    key = picker(profiles, 'search_ref', 'Reference player')
    if key is None: return
    q = engine.reference(*key)
    profile_card(q)
    observed = sorted(profiles.season_start.unique().tolist())
    default = LATEST_SEASON if LATEST_SEASON in observed else observed[-1]
    with st.expander('Recruitment filters', expanded=True):
        a,b,c = st.columns(3)
        start = a.selectbox('Earliest candidate season', observed, index=observed.index(default), format_func=season_label, key='search_start')
        ends = [x for x in observed if x >= start]
        end = b.selectbox('Latest candidate season', ends, index=ends.index(default) if default in ends else 0, format_func=season_label, key='search_end')
        mins = c.number_input('Minimum minutes', min_value=450, value=900, step=50, key='search_minutes')
        leagues = st.multiselect('Candidate competitions (empty = all)', sorted(profiles.comp.unique().tolist()), key='search_leagues', format_func=league_label)
        a,b,c = st.columns(3)
        age_on = a.checkbox('Apply maximum season-start age', key='search_age_on')
        max_age = b.number_input('Maximum age (inclusive)', min_value=0, max_value=100, value=22, disabled=not age_on, key='search_age')
        uncertain = c.checkbox('Include possibly eligible ages', disabled=not age_on, key='search_uncertain')
        a,b = st.columns(2)
        exclude = a.checkbox('Exclude known ended careers', value=True, key='search_ended')
        top = b.selectbox('Maximum results', [5,10,20,50], index=1, key='search_top')
    cfg = SearchFilters(season_min=int(start), season_max=int(end), min_minutes=int(mins),
                        max_age=int(max_age) if age_on else None, allow_uncertain=bool(age_on and uncertain),
                        leagues=tuple(leagues) if leagues else None, exclude_ended=exclude, top_k=int(top))
    if end > q.season_start:
        st.caption('Candidate seasons extend beyond the reference season. This is a retrospective comparison, not an as-of forecast.')
    if not exclude:
        st.warning('Known ended careers may appear. Current availability is not verified.')
    result = engine.search(*key, cfg)
    a,b = st.columns(2)
    a.metric('Eligible unique candidates', result.eligible_count)
    b.metric('Returned recommendations', result.returned_count)
    if result.fewer_than_requested:
        st.warning(f'Only {result.eligible_count} eligible players found. Filters have not been relaxed.')
    if result.recommendations.empty:
        st.info('No eligible candidates. Change recruitment filters to try again.'); return
    hits = result.recommendations
    detailed = display_table(hits)
    main_cols = ['Rank','Player','Last observed club','Competition','Season','Minutes','Season-start age','RMS distance']
    show_table(detailed[[c for c in main_cols if c in detailed]])
    with st.expander('Full recommendation details — archetypes, warnings and feature gaps'):
        show_table(detailed)
    st.subheader('Why are they similar?')
    opts = {profile_key(r): f"#{int(r['rank'])} · {profile_label(r)}" for _,r in hits.iterrows()}
    selected = st.selectbox('Inspect recommendation', list(opts), format_func=opts.__getitem__, key='search_candidate')
    candidate = engine.reference(*selected)
    left,right = st.columns(2)
    with left: profile_card(q)
    with right: profile_card(candidate)
    st.button('Open full profile', on_click=open_profile, args=(selected,), key='candidate_open')
    rank = int(hits.loc[hits.player_id.eq(candidate.player_id), 'rank'].iloc[0])
    e = result.explanations.loc[result.explanations['rank'].eq(rank)].copy()
    e['feature'] = e['feature'].map(feature_label)
    names = comparison_names(q, candidate)
    e['Share of squared distance (%)'] = (e.distance_contribution * 100).round(2)
    closest = e.sort_values('absolute_z_gap',kind='stable').head(3)
    largest = e.sort_values('absolute_z_gap',ascending=False,kind='stable').head(3)
    a,b = st.columns(2)
    with a:
        st.markdown('**Closest statistical features**')
        for row in closest.itertuples(): st.write(f'{row.feature} · gap {row.absolute_z_gap:.3f}')
    with b:
        st.markdown('**Largest statistical differences**')
        for row in largest.itertuples(): st.write(f'{row.feature} · gap {row.absolute_z_gap:.3f}')
    st.markdown('**Contribution to squared distance**')
    contributions = e.sort_values('Share of squared distance (%)',ascending=False,kind='stable')
    st.plotly_chart(horizontal_figure(contributions.feature,[('Distance contribution',contributions['Share of squared distance (%)'])],
                    axis_title='Share of squared distance (%)',percentile=True),width='stretch')
    st.caption('Distance contributions describe squared statistical gaps, not causal importance. Exact matches have zero contribution. Smaller feature gaps indicate closer values, not necessarily stronger performance.')
    with st.expander('Advanced statistics — standardized feature comparison'):
        st.plotly_chart(horizontal_figure(e.feature,[(names[0],e.reference_z),(names[1],e.candidate_z)],axis_title='Standardized value (z)'),width='stretch')
        show_table(e[['feature','reference_z','candidate_z','absolute_z_gap','Share of squared distance (%)']].round(3).rename(columns={'feature':'Feature','reference_z':names[0]+' z','candidate_z':names[1]+' z','absolute_z_gap':'Absolute gap'}))


def comparison(engine, profiles):
    st.title('Player comparison')
    role = st.selectbox('Shared position', list(engine.roles), key='compare_role')
    left,right = st.columns(2)
    with left: a = picker(profiles, 'compare_a', 'Reference profile', role)
    with right: b = picker(profiles, 'compare_b', 'Comparison profile', role)
    if a is None or b is None: return
    if a == b:
        st.info('Choose two different historical profiles.'); return
    with left: profile_card(engine.reference(*a))
    with right: profile_card(engine.reference(*b))
    table, rms = compare_profiles(engine, a, b)
    st.metric('RMS distance (same position)', f'{rms:.4f}')
    q1, q2 = engine.reference(*a), engine.reference(*b)
    t1,n1 = percentile_profile(engine,q1); t2,n2 = percentile_profile(engine,q2)
    st.subheader('Positional percentile comparison')
    percentile_caption(q1,n1); percentile_caption(q2,n2)
    names = comparison_names(q1,q2)
    l,r = st.columns(2)
    with l: radar([t1,t2],names)
    with r: percentile_bars([t1,t2],names)
    raw = raw_for_ui()
    out = pd.DataFrame({'Feature':t1.Feature,
                        names[0]+' · value':raw_values(raw,q1,t1['Feature ID']),
                        names[1]+' · value':raw_values(raw,q2,t2['Feature ID']),
                        names[0]+' · percentile':t1.Percentile.round(1),
                        names[1]+' · percentile':t2.Percentile.round(1),
                        'Interpretation':t1['Feature ID'].map(metric_direction)})
    show_table(out.round(3))
    st.caption('Each percentile uses its own season cohort. Source values are exact feature matches only; missing fields stay blank.')
    with st.expander('Standardized distance details'):
        table.Feature = table.Feature.map(feature_label)
        show_table(table.rename(columns={'Reference z':names[0]+' z','Comparison z':names[1]+' z'}).round(3))
        st.caption('Only compare RMS distances within the same positional feature space.')


def main():
    st.markdown('''<style>
/* ScoutIQ UI polish v1 — presentation only */
[data-testid="stAppViewContainer"] h1 {
    border-left: 5px solid #20bda5; padding-left: .65rem;
}
[data-testid="stMainBlockContainer"] h2 {
    border-bottom: 1px solid #209e9b55; padding-bottom: .3rem;
}
[data-testid="stMetric"] {
    border: 1px solid #209e9b45; border-top: 3px solid #20bda5;
    border-radius: 10px; padding: .65rem .7rem;
    background: linear-gradient(135deg, #20bda510, transparent 80%);
    min-width: 0; box-sizing: border-box;
}
[data-testid="stColumn"]:nth-of-type(3n+2) [data-testid="stMetric"] {
    border-top-color: #6399eb; background: linear-gradient(135deg, #6399eb15, transparent 80%);
}
[data-testid="stColumn"]:nth-of-type(3n) [data-testid="stMetric"] {
    border-top-color: #d7a64b; background: linear-gradient(135deg, #d7a64b13, transparent 80%);
}
[data-testid="stMetricValue"] {font-weight: 650; font-size: clamp(1.15rem, 2vw, 1.8rem);}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 12px;}
[data-testid="stSidebar"] {border-right: 1px solid #209e9b44;}
[data-testid="stSidebar"] h1 {border-left: 4px solid #20bda5; padding-left: .55rem;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: #20bda51c; border-left: 3px solid #20bda5;
    border-radius: 5px; padding: .3rem .45rem;
}
[data-testid="stExpander"] details {border-color: #6399eb44;}
</style>''', unsafe_allow_html=True)
    st.sidebar.title('⚽ ScoutIQ')
    st.sidebar.caption('Football intelligence · Local MVP v3')
    page = st.sidebar.radio('Navigation', ['Overview','Player explorer','Player profile','Similar players','Player comparison'], key='nav')
    if st.sidebar.button('Reload and verify local artifacts'):
        load_engine.clear()
        load_raw.clear()
    st.sidebar.warning('Local research only. Source rights unresolved. Do not deploy or publish player-level data.')
    try:
        engine = load_engine(str(ROOT))
    except Exception as exc:
        st.error('The local similarity artifacts could not be loaded or verified. The app will not use unverified data.')
        st.code(f'{type(exc).__name__}: {exc}', language=None)
        st.info('Use the project Python environment and confirm Notebooks 12–14 completed. Investigate stale fingerprints before rebuilding any artifacts.')
        st.stop()
    profiles = engine.profiles()
    st.caption(NOTICE)
    {'Overview':overview,'Player explorer':explorer,'Player profile':full_profile,'Similar players':recruitment,'Player comparison':comparison}[page](engine, profiles)


if __name__ == '__main__':
    main()
