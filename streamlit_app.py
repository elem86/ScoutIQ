"""ScoutIQ local MVP. Run from the repository root with Streamlit."""
from pathlib import Path
import pandas as pd
import streamlit as st
from src.scoutiq_similarity import SimilarityEngine, SearchFilters, NOTICE, LATEST_SEASON
from src.scoutiq_app_support import (age_label, season_label, profile_key, profile_label,
                                     discover, compare_profiles, display_table)

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='ScoutIQ | Recruitment intelligence', page_icon='⚽', layout='wide')


@st.cache_resource(show_spinner='Verifying source fingerprints and loading the local index…')
def load_engine(root):
    return SimilarityEngine.from_project(root)


def show_table(frame):
    st.dataframe(frame, hide_index=True, use_container_width=True)


def picker(profiles, prefix, title, role=None):
    """Always select a complete profile key; never automatically resolve by name."""
    st.markdown(f'**{title}**')
    name = st.text_input('Player name (substring)', key=f'{prefix}_name')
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
    st.subheader(str(row.player))
    st.caption(f'{row.profile_last_team} · {row.comp} · {season_label(row.season_start)} · ID {row.player_id}')
    a, b, c = st.columns(3)
    a.metric('Minutes', f'{int(row.minutes):,}')
    b.metric('Season-start age', age_label(row))
    c.metric('Position', str(row.primary_position))
    st.write(f'**Archetype:** {row.archetype}  |  **Career status:** {row.career_status}')
    st.caption(f'Assignment warning: {row.assignment_warning} · Role shift warning: {row.role_shift_warning} · Birth-date status: {row.birth_date_status}')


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
        st.bar_chart(profiles.primary_position.value_counts().rename('Profiles'))
    with right:
        st.subheader('Profiles by season')
        counts = profiles.groupby('season_start').size().rename('Profiles')
        counts.index = counts.index.map(season_label)
        st.bar_chart(counts)
    st.subheader('Methodology')
    st.markdown('RMS distance uses equally weighted standardized features within each position. Smaller distance means a closer statistical profile. Archetypes are descriptive, not eligibility filters. The historical top-10 self-retrieval diagnostic is not a measure of scouting accuracy.')
    st.caption('Automated analytical parity passed in Notebook 14. Manual football review: informal inspection only; structured 63-pair assessment not completed.')


def explorer(engine, profiles):
    st.title('Player explorer')
    name = st.text_input('Search player name', key='explorer_name')
    a,b,c = st.columns(3)
    roles = a.multiselect('Position', list(engine.roles))
    seasons = b.multiselect('Season', sorted(profiles.season_start.unique().tolist(), reverse=True), format_func=season_label)
    leagues = c.multiselect('Competition code', sorted(profiles.comp.unique().tolist()))
    mins = st.number_input('Minimum minutes', min_value=450, value=450, step=50)
    p = discover(profiles, name, roles or None, seasons or None, leagues or None, int(mins))
    st.write(f'**{len(p):,} matching historical profiles** — {p.player_id.nunique():,} distinct players')
    st.caption('Explorer includes historical and ended careers. It is not an eligibility shortlist.')
    if p.empty:
        st.info('No profiles match the selected filters.'); return
    show_table(display_table(p.head(200)))
    if len(p)>200:
        st.caption('Showing the first 200 profiles. Narrow the filters to find others.')
    key = picker(p, 'explorer_detail', 'Inspect a profile')
    if key is not None:
        q = engine.reference(*key)
        profile_card(q)
        st.subheader('Standardized positional features')
        vals = pd.DataFrame({'Feature':[x.removeprefix('z__') for x in engine.features(q.primary_position)],
                             'Standardized value':[float(q[x]) for x in engine.features(q.primary_position)]})
        st.bar_chart(vals.set_index('Feature'))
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
        leagues = st.multiselect('Candidate competitions (empty = all)', sorted(profiles.comp.unique().tolist()), key='search_leagues')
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
    show_table(display_table(hits))
    st.subheader('Why are they similar?')
    opts = {profile_key(r): f"#{int(r['rank'])} · {profile_label(r)}" for _,r in hits.iterrows()}
    selected = st.selectbox('Inspect recommendation', list(opts), format_func=opts.__getitem__, key='search_candidate')
    candidate = engine.reference(*selected)
    profile_card(candidate)
    rank = int(hits.loc[hits.player_id.eq(candidate.player_id), 'rank'].iloc[0])
    e = result.explanations.loc[result.explanations['rank'].eq(rank)].copy()
    st.bar_chart(e.set_index('feature')[['reference_z','candidate_z']].rename(columns={'reference_z':'Reference','candidate_z':'Candidate'}))
    e['Share of squared distance (%)'] = (e.distance_contribution * 100).round(2)
    show_table(e[['feature','reference_z','candidate_z','absolute_z_gap','Share of squared distance (%)']].round(3).rename(columns={'feature':'Feature','reference_z':'Reference z','candidate_z':'Candidate z','absolute_z_gap':'Absolute gap'}))
    st.caption('Distance contributions describe squared statistical gaps, not causal importance. Exact matches have zero contribution. Smaller feature gaps indicate closer values, not necessarily stronger performance.')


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
    st.bar_chart(table.set_index('Feature')[['Reference z','Comparison z']])
    show_table(table.round(3))
    st.caption('Only compare distances within the same positional feature space. These standardized features are not ability scores or percentiles.')


def main():
    st.sidebar.title('⚽ ScoutIQ')
    st.sidebar.caption('Football intelligence · Local MVP')
    page = st.sidebar.radio('Navigation', ['Overview','Player explorer','Similar players','Player comparison'])
    if st.sidebar.button('Reload and verify local artifacts'):
        load_engine.clear()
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
    {'Overview':overview,'Player explorer':explorer,'Similar players':recruitment,'Player comparison':comparison}[page](engine, profiles)


if __name__ == '__main__':
    main()
