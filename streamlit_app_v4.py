"""ScoutIQ local MVP. Run from the repository root with Streamlit."""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine, SearchFilters
from src.scoutiq_nine_role_navigation import (
    selector_key_for_profile, request_profile, role_selected, apply_requested_navigation,
)
from src.scoutiq_similarity import NOTICE, LATEST_SEASON
from src.scoutiq_similarity_weights import weighted_search, normalized_weights
from src.scoutiq_watchlist_navigation import request_save, request_comparison, COMPARE_PAIR
from src.scoutiq_profile_recommendations import (
    FULL_REFERENCE, profile_search_filters, profile_recommendations, request_full_search,
)
from src.scoutiq_watchlists_ui import watchlists_page
from src.scoutiq_reports_ui import profile_report_panel, comparison_report_panel
from src.scoutiq_written_reports_ui import written_report_panel
from src.scoutiq_criteria_ui import recruitment_criteria_page
from src.scoutiq_recruitment_assistant_ui import assistant_page
from src.scoutiq_overview_launcher import overview_launcher
from src.scoutiq_visual_ui import visual_page, extended_profile_panel
from src.scoutiq_pca_maps_ui import pca_page
from src.scoutiq_team_profiles_ui import team_page, clear_team_cache
from src.scoutiq_shadow_squads_ui import shadow_page
from src.scoutiq_history_ui import historical_profile_panel
from src.scoutiq_match_ui import match_profile_panel
from src.scoutiq_watchlists import find_profile
from src.scoutiq_nine_role_app_support import (
    age_label, season_label, profile_key, profile_label, discover, compare_profiles,
    display_table, league_label, feature_label, percentile_profile, raw_values,
    comparison_names, metric_direction, radar_figure, horizontal_figure,
    role_options, resolve_display_profile, exact_position_record, load_position_raw, load_usage, position_usage_table, usage_total,
    position_attacking_totals, descriptive_percentiles, scouting_catalog, sample_label, shared_radar_tables,
)

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='ScoutIQ | Recruitment intelligence', page_icon='⚽', layout='wide')


@st.cache_resource(show_spinner='Verifying source fingerprints and loading the local index…')
def load_engine(root):
    return NineRoleSimilarityEngine.from_project(root)


def show_table(frame):
    # Presentation only: keep full precision for calculations and PDF generation.
    columns = {c: st.column_config.NumberColumn(format="%.1f")
               for c in frame.columns if "percentile" in str(c).lower()
               and pd.api.types.is_numeric_dtype(frame[c])}
    st.dataframe(frame, hide_index=True, width="stretch", column_config=columns)


def picker(profiles, prefix, title, role=None, search=True, min_minutes=1):
    """Always select a complete profile key; never automatically resolve by name."""
    st.markdown(f'**{title}**')
    name = st.text_input('Player name (substring)', key=f'{prefix}_name') if search else ''
    p = discover(profiles, name=name, roles=None if role is None else [role], min_minutes=min_minutes)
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


def format_output_total(value, *, integer=False):
    if value is None:
        return '—'
    return f'{value:,.0f}' if integer else f'{value:,.2f}'


def profile_card(row):
    with st.container(border=True):
        st.subheader(str(row.player))
        st.caption(f'{row.profile_last_team} · {league_label(row.comp)} · {season_label(row.season_start)}')
        st.write(f'**Recorded position: {row.primary_position}**')
        st.caption(f'Archetype: {row.archetype}')
        if str(row.archetype).startswith('Not assigned'):
            st.caption('This position has recorded statistics but no validated similarity-model cluster assignment.')
        else:
            st.caption('Archetype describes a historical cluster, not every individual metric.')
            if str(row.primary_position) == 'Winger':
                st.caption('Winger similarity uses 11 features; Winger archetypes use a separately selected eight-feature clustering model.')
        a, b = st.columns(2)
        a.metric('Minutes', f'{int(row.minutes):,}')
        a.caption(f'{sample_label(row.minutes)} sample')
        if row.minutes < 450:
            a.caption('Limited exposure — interpret rates cautiously.')
        age, sep, status = age_label(row).partition(' (')
        b.metric('Season-start age', age)
        if sep:
            b.caption(status.rstrip(')'))
        # Always show attacking output for this exact recorded position,
        # including roles whose similarity model deliberately excludes xG.
        totals = position_attacking_totals(raw_for_ui(), row)
        st.caption(f'Attacking output · {row.primary_position} · {season_label(row.season_start)} (selected role only)')
        goal, assist, ga, xg, xa = st.columns(5)
        goal.metric('Goals', format_output_total(totals['goals'], integer=True))
        assist.metric('Assists', format_output_total(totals['assists'], integer=True))
        ga.metric('G+A', format_output_total(totals['goals'] + totals['assists'] if totals['goals'] is not None and totals['assists'] is not None else None, integer=True))
        xg.metric('xG', format_output_total(totals['xg']))
        xa.metric('xA', format_output_total(totals['xa']))
        with st.expander('Profile metadata and warnings'):
            st.write(f'Player ID: {row.player_id} · Career status: {row.career_status}')
            if not str(row.archetype).startswith('Not assigned'):
                st.caption('Cluster descriptions use historical model benchmarks; season-specific percentiles can differ. Borderline assignments warrant extra caution.')
            st.caption(f'Assignment warning: {row.assignment_warning} · Role shift warning: {row.role_shift_warning} · Birth-date status: {row.birth_date_status}')
            if bool(row.get('archetype_review_required', False)):
                st.caption('Archetype label has not been validated with independent film review.')
            if pd.notna(row.get('season_primary_position_original')):
                st.caption(f'Season primary recorded position before taxonomy consolidation: {row.season_primary_position_original}')


@st.cache_data(show_spinner=False)
def load_raw(root):
    # Four-part identity; merged Winger source is recalculated, not borrowed
    # from the overall season or a former wide role.
    return load_position_raw(root)


@st.cache_data(show_spinner=False)
def load_position_usage(root):
    return load_usage(root)


def raw_for_ui():
    try:
        return load_raw(str(ROOT))
    except (OSError, ValueError, ImportError) as exc:
        st.caption('Exact position-level feature values unavailable; standardized percentiles remain available.')
        st.caption(f'Optional feature-source diagnostic: {type(exc).__name__}: {exc}')
        return None


def show_recorded_position_usage(row):
    try:
        source = load_position_usage(str(ROOT))
        usage = position_usage_table(source, row)
    except (OSError, ValueError, ImportError) as exc:
        st.caption(f'Recorded position-minute breakdown unavailable: {type(exc).__name__}: {exc}')
        return
    if usage.empty:
        st.caption('No recorded position usage available for this season.')
        return
    st.subheader('Recorded positions in this season')
    a,b=st.columns([3,1])
    with a:
        fig=px.bar(usage.sort_values('Minutes'),x='Minutes',y='Position',orientation='h',
                   text='Share (%)',color_discrete_sequence=['#35D5AD'])
        fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside',cliponaxis=False)
        fig.update_layout(template='plotly_dark',height=max(220,65*len(usage)+90),
                          margin=dict(l=5,r=45,t=10,b=30),
                          paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig,width='stretch')
    with b:
        st.metric('All recorded minutes',f'{usage_total(usage):,}')
        st.caption('Includes unclassified substitute minutes; not restricted to ML-eligible roles.')
    st.caption('One recorded role is attributed per match appearance. This does not resolve in-match tactical position switches.')
    with st.expander('All position-minute values'):
        show_table(usage)



def radar(tables, names, *, key=None, style=None):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    if key is None:
        raise ValueError('A stable chart key is required')
    if style is None:
        style = chart_style(key)
    if style == 'Pizza':
        render_pizzas(tables, names, key=key)
        return
    fig = radar_figure(tables, names)
    if not fig.data:
        st.info('No benchmark cohort available for this selection.'); return
    st.plotly_chart(fig, width='stretch', key=key)


def percentile_bars(tables, names):
    if not any(t.Percentile.notna().any() for t in tables):
        st.info('No benchmark cohort available for this selection.'); return
    st.plotly_chart(horizontal_figure(tables[0].Feature, [(n,t.Percentile) for n,t in zip(names,tables)],
                    axis_title='Numeric percentile (0–100)', percentile=True), width='stretch')


def radar_and_bars(tables, names, *, key):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    style = chart_style(key)
    if style == 'Pizza':
        render_pizzas(tables, names, key=key)
        with st.expander('Percentile bar chart'):
            percentile_bars(tables, names)
    else:
        left, right = st.columns(2)
        with left: radar(tables, names, key=key, style='Radar')
        with right: percentile_bars(tables, names)


def percentile_caption(row, n):
    st.caption(f'{season_label(row.season_start)} · {row.primary_position} · {n:,} eligible historical profiles (≥900 minutes, all covered competitions). Percentile is the midrank of the standardized numeric value; higher does not always mean better. Clipping can create ties. Not an ability score.')
    if row.minutes < 900:
        st.warning('Selected profile has fewer than 900 minutes; interpret its benchmark comparison cautiously.')


def save_profile_button(row, key, label='Add to watchlist'):
    st.button(label, on_click=request_save, args=(st.session_state, profile_key(row)), key=key)
    if st.session_state.get('nav') != 'Shadow squads':
        from src.scoutiq_shadow_quick_add_ui import quick_add_button
        quick_add_button(row, key)


def similar_players_preview(engine, q, raw, ml_ready):
    """Show actual same-role recommendations without leaving the player profile."""
    with st.expander(f'Similar players · {q.primary_position}', expanded=True):
        if not ml_ready:
            st.info('This recorded position has no ML-ready reference profile. You can still inspect its statistics and compare it with other recorded players using Player comparison.')
            return
        key = profile_key(q)
        scope = 'profile_sim_' + repr(key)
        st.caption(f'{season_label(q.season_start)} · Same recorded position · All covered competitions. Known ended careers are excluded. Smaller RMS distance means closer statistical style, not better ability.')
        a, b = st.columns(2)
        mins = a.selectbox('Candidate minimum minutes', [450, 900, 1800], index=1, key=scope+'_mins')
        top = b.selectbox('Number of similar players', [5, 10, 20], index=1, key=scope+'_top')
        cfg = profile_search_filters(q, int(mins), int(top))
        result = profile_recommendations(engine, q, ml_ready=ml_ready, min_minutes=int(mins), top_k=int(top))
        st.caption(f'{result.returned_count:,} recommendations from {result.eligible_count:,} eligible unique players. Filters are not relaxed.')
        st.button('Open full Similar Players search', on_click=request_full_search,
                  args=(st.session_state, key, cfg), key=scope+'_full')
        hits = result.recommendations
        if hits.empty:
            st.info('No eligible similar players in this season. Adjust the minimum minutes or open the full search for more filters.')
            return
        from src.scoutiq_shadow_quick_add_ui import batch_add_button
        batch_add_button(hits, scope+'_shadow_results')
        table = display_table(hits)
        cols = ['Rank','Player','Last observed club','Competition','Season','Minutes','Season-start age','RMS distance','Archetype']
        show_table(table[[c for c in cols if c in table]])
        opts = {profile_key(r): f"#{int(r['rank'])} · {profile_label(r)}" for _, r in hits.iterrows()}
        candidate_key = scope+'_candidate'
        # A changed filter can remove a previous selection; reset before creating its widget.
        if st.session_state.get(candidate_key) not in opts:
            st.session_state[candidate_key] = next(iter(opts))
        chosen = st.selectbox('Compare with recommendation', list(opts), format_func=opts.__getitem__, key=candidate_key)
        candidate = engine.reference(*chosen)
        names = comparison_names(q, candidate)
        left, right = st.columns(2)
        left.button('Open recommended profile', on_click=open_profile, args=(chosen,), key=scope+'_open')
        right.button('Open side-by-side comparison', on_click=request_comparison, args=(st.session_state, key, chosen), key=scope+'_compare')
        save_profile_button(candidate, scope+'_save', 'Save recommendation to watchlist')
        t1, n1 = descriptive_percentiles(q, raw)
        t2, n2 = descriptive_percentiles(candidate, raw)
        a, b = shared_radar_tables(t1, t2)
        if len(a) >= 3:
            radar([a, b], names, key=scope+'_radar')
            st.caption(f'Scouting percentiles: {n1:,} and {n2:,} same-role, same-season benchmark profiles with 900+ minutes; at least 10 finite peers per metric. Missing axes are omitted.')
        else:
            # Fall back to the actual model feature percentiles, explicitly labeled.
            t1, n1 = percentile_profile(engine, q)
            t2, n2 = percentile_profile(engine, candidate)
            a, b = shared_radar_tables(t1, t2)
            if len(a) >= 3:
                st.caption('Scouting benchmark unavailable; showing similarity-model feature percentiles instead.')
                radar([a, b], names, key=scope+'_model_radar')
            else:
                st.caption('Fewer than three shared percentiles are available. Rankings and profile links remain available.')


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
    raw = raw_for_ui()
    try:
        q, ml_ready = resolve_display_profile(engine, engine.profiles(), raw, key)
    except (KeyError, ValueError) as exc:
        st.error(f'Unable to load the selected recorded-position profile: {exc}')
        return
    alternatives = role_options(engine.profiles(), q, raw)
    if len(alternatives)>1:
        st.caption('Choose any recorded position, including roles with fewer than 450 minutes or incomplete ML features.')
        ml_keys = set(profile_key(r) for _,r in profiles.loc[
            profiles.ml_ready
            &
            profiles.comp.astype(str).eq(str(q.comp))
            & profiles.season.astype(str).eq(str(q.season))
            & profiles.player_id.astype(str).eq(str(q.player_id))
        ].iterrows())
        labels = {}
        for k in alternatives:
            source_row = exact_position_record(raw, pd.Series({'comp':k[0], 'season':k[1], 'player_id':k[2], 'position_group_observed':k[3]})) if raw is not None else None
            mins = int(source_row['minutes']) if source_row is not None else int(engine.reference(*k).minutes)
            status = 'ML-ready' if k in ml_keys else ('descriptive only · under 450 min' if mins < 450 else 'descriptive only · not ML-ready')
            labels[k] = f'{k[3]} · {mins:,} minutes · {status}'
        selector_key = selector_key_for_profile(key)
        if st.session_state.get(selector_key) != key:
            st.session_state[selector_key] = key
        st.selectbox('Switch recorded position', alternatives,
                     format_func=labels.__getitem__, key=selector_key,
                     on_change=on_position_selected, args=(selector_key,))
        st.caption('Changing position updates the recorded-role statistics immediately. Unclassified substitute minutes remain in the season breakdown below.')
    if not ml_ready:
        if float(q.minutes)<450:
            st.warning(f'{q.primary_position}: only {int(q.minutes):,} recorded minutes. Descriptive totals and exploratory percentiles are available, but this role is below the 450-minute ML candidate threshold. No similarity ranking or archetype is assigned.')
        else:
            st.warning(f'{q.primary_position}: {int(q.minutes):,} recorded minutes, but this role is absent from the complete-case ML index. Descriptive statistics are available; model benchmarks and similarity rankings are not assigned to this player-position profile.')
    profile_card(q)
    save_profile_button(q, "full_profile_watchlist")
    show_recorded_position_usage(q)
    historical_profile_panel(q, raw, profiles, lambda: load_position_usage(str(ROOT)), open_profile)
    match_profile_panel(q, ROOT, lambda: load_position_usage(str(ROOT)))
    # Editorial scouting view: intentionally differs by recorded position.
    # This is NOT the similarity feature space or its distance calculation.
    st.subheader(f'{q.primary_position} — scouting performance')
    scouting, n_scout = descriptive_percentiles(q, raw)
    if scouting.empty:
        st.info('Exact position-level statistics or a suitable same-role benchmark are unavailable for this selection.')
    else:
        st.caption(f'Descriptive statistics recorded as {q.primary_position} only. Compared with {n_scout:,} recorded profiles in the same position and season (at least 900 minutes; ML eligibility not required). Each metric requires at least 10 finite peer values; missing values remain missing.')
        plot_scouting = scouting.dropna(subset=['Percentile'])
        if len(plot_scouting)>=3:
            radar_and_bars([plot_scouting],[str(q.player)], key='profile_scouting_chart')
        else:
            st.info('Fewer than three comparable features are available; showing the individual statistics without a radar.')
        show_table(scouting[['Feature','Source feature value','Percentile','Benchmark n','Interpretation']].round(3))
        st.caption('Percentiles describe relative volume or efficiency, not talent or role suitability. Higher is not always better (for example, errors). These scouting metrics do not modify similarity rankings.')
    assessment=written_report_panel(ROOT,q)
    extended_profile_panel(q, raw, profiles)
    profile_report_panel(engine,q,raw,scouting,ml_ready,lambda: load_position_usage(str(ROOT)),assessment=assessment)
    similar_players_preview(engine, q, raw, ml_ready)
    if ml_ready:
        with st.expander(f'Advanced · Similarity-model feature radar · {q.primary_position}'):
            table, n = percentile_profile(engine,q)
            percentile_caption(q,n)
            radar_and_bars([table],[str(q.player)], key='profile_model_chart')
            table['Source feature value'] = raw_values(raw,q,table['Feature ID'])
            table['Percentile'] = table['Percentile'].round(1)
            table['Interpretation'] = table['Feature ID'].map(metric_direction)
            show_table(table[['Feature','Source feature value','Percentile','Interpretation']].round(3))
            with st.expander('Advanced standardized model features'):
                show_table(table[['Feature','Standardized value']].round(3))
            st.caption('These are only the features used in the position-specific similarity calculation. The broader scouting radar above deliberately includes additional statistics such as xG where available.')
    else:
        st.caption('Similarity-model radar is not available for this recorded position because it has no complete-case ML profile. The scouting statistics above use exact recorded-role observations.')
    st.subheader('Observed career history')
    history = discover(profiles.loc[profiles.player_id.eq(q.player_id)], min_minutes=1)
    show_table(display_table(history))
    options = {profile_key(r): profile_label(r) for _,r in history.iterrows()}
    chosen = st.selectbox('Open another recorded historical profile', list(options), index=list(options).index(key) if key in options else None,
                          format_func=options.__getitem__, key=f'history_{key[0]}_{key[1]}_{key[2]}')
    if chosen is not None and chosen != key:
        st.button('Open selected historical profile', on_click=open_profile, args=(chosen,), key='history_open')


def open_profile(key):
    """Queue navigation safely from either a widget callback or an inline action."""
    request_profile(st.session_state, key)


def on_position_selected(selector_key):
    """Run before the widget tree is rebuilt, so plots use the selected role."""
    role_selected(st.session_state, selector_key)


def overview(engine, profiles):
    st.title('Recruitment overview')
    overview_launcher()
    st.write('Explore nine recorded positional groups, including consolidated Wingers, and discover statistically similar players. A player can have multiple position-specific profiles in the same season.')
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
    st.markdown('RMS distance uses equally weighted standardized features within each position. The new Winger retrieval uses **11** features, while its two descriptive archetypes come from the separately selected **eight-feature** clustering model. Smaller distance means a closer statistical profile, not a stronger player. Distances are not comparable across positions.')
    st.caption('Nine-role release candidate validated locally in Notebook 20. Technical parity is not recruitment accuracy. Structured independent football/film review remains deferred; source rights remain unresolved.')


def explorer(engine, profiles):
    st.title('Player explorer')
    name = st.text_input('Search player name', key='explorer_name')
    a,b,c = st.columns(3)
    roles = a.multiselect('Position', list(engine.roles))
    seasons = b.multiselect('Season', sorted(profiles.season_start.unique().tolist(), reverse=True), format_func=season_label)
    leagues = c.multiselect('Competition', sorted(profiles.comp.unique().tolist()), format_func=league_label)
    mins = st.number_input('Minimum recorded minutes', min_value=1, value=1, step=50, key='explorer_min_minutes')
    p = discover(profiles, name, roles or None, seasons or None, leagues or None, int(mins))
    st.write(f'**{len(p):,} matching historical profiles** — {p.player_id.nunique():,} distinct players')
    st.caption('Explorer includes historical and ended careers. One player may have multiple position profiles in one season. Winger includes former wide-midfielder roles; full-backs and wing-backs remain separate. This is not an eligibility shortlist.')
    if p.empty:
        st.info('No profiles match the selected filters.'); return
    show_table(display_table(p.head(200)))
    if len(p)>200:
        st.caption('Showing the first 200 profiles. Narrow the filters to find others.')
    key = picker(p, 'explorer_detail', 'Inspect a profile', search=False)
    if key is not None:
        q, ml_ready = resolve_display_profile(engine, engine.profiles(), raw_for_ui(), key)
        profile_card(q)
        st.button('Open full profile', on_click=open_profile, args=(key,), key='explorer_open')
        save_profile_button(q, 'explorer_watchlist')
        st.caption('Open the full player profile for percentiles, radar and career history.')
        if ml_ready:
            with st.expander('Advanced statistics — standardized positional features'):
                vals = pd.DataFrame({'Feature':[feature_label(x) for x in engine.features(q.primary_position)],
                                 'Standardized value':[float(q[x]) for x in engine.features(q.primary_position)]})
                show_table(vals.round(3))
                st.caption('Standardized values are not percentiles or ability grades.')
        else:
            st.caption('Descriptive profile only; similarity-model features are not assigned.')


def recruitment(engine, profiles):
    st.title('Similar players')
    st.write('Choose a specific recorded-position profile, then configure recruitment filters. The default uses equal-weight RMS distance within that same position; optional custom weights prioritize closeness in selected features. Winger retrieval uses 11 features.')
    key = st.session_state.get(FULL_REFERENCE)
    if key is not None:
        if st.button('Choose another reference player', key='clear_profile_similarity_reference'):
            st.session_state.pop(FULL_REFERENCE, None)
            st.rerun()
        try:
            q = engine.reference(*key)
        except KeyError:
            st.warning('The requested reference is no longer available in the similarity index. Choose another reference player.')
            return
    else:
        key = picker(profiles, 'search_ref', 'Reference player')
        if key is None: return
        q = engine.reference(*key)
    profile_card(q)
    save_profile_button(q, 'search_reference_watchlist', 'Save reference to watchlist')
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
    mode = st.radio('Similarity weighting', ['Default — equal weights', 'Custom feature weights'], key='similarity_weight_mode', horizontal=True)
    custom = mode == 'Custom feature weights'
    if custom:
        cols = engine.features(q.primary_position)
        scope = 'similarity_weights_' + q.primary_position
        keys = {c: scope + '_' + c for c in cols}
        def reset_weights():
            for widget_key in keys.values():
                st.session_state[widget_key] = 5
        with st.expander('Custom similarity weights', expanded=True):
            st.caption('Importance 0–10: higher means a gap matters more; zero ignores that feature. Weights are normalized. This ranks closeness, not higher performance.')
            st.button('Reset to equal weights', key=scope+'_reset', on_click=reset_weights)
            weights = {}
            layout = st.columns(2)
            for i, c in enumerate(cols):
                weights[c] = layout[i % 2].slider(feature_label(c.removeprefix('z__')), 0, 10, 5, key=keys[c])
            if not any(weights.values()):
                st.warning('Select at least one feature with positive importance.')
                return
            w = normalized_weights(cols, weights)
            show_table(pd.DataFrame({'Feature':[feature_label(c.removeprefix('z__')) for c in cols],
                                     'Importance':list(weights.values()), 'Normalized weight (%)':(100*w).round(1)}))
        st.caption('Exploratory weighted RMS on the verified standardized features. The default validated model, archetypes, written reports and PDF exports are unchanged. Distances from different weight settings are not directly comparable.')
        result = weighted_search(engine, *key, cfg, weights=weights)
    else:
        result = engine.search(*key, cfg)
    a,b = st.columns(2)
    a.metric('Eligible unique candidates', result.eligible_count)
    b.metric('Returned recommendations', result.returned_count)
    if result.fewer_than_requested:
        st.warning(f'Only {result.eligible_count} eligible players found. Filters have not been relaxed.')
    if result.recommendations.empty:
        st.info('No eligible candidates. Change recruitment filters to try again.'); return
    hits = result.recommendations
    from src.scoutiq_shadow_quick_add_ui import batch_add_button
    batch_add_button(hits, 'similar_players_results')
    detailed = display_table(hits)
    distance_label = 'Weighted RMS distance' if custom else 'RMS distance'
    if custom:
        detailed = detailed.rename(columns={'RMS distance':distance_label, 'Largest gaps':'Largest distance drivers'})
    main_cols = ['Rank','Player','Last observed club','Competition','Season','Minutes','Season-start age',distance_label]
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
    save_profile_button(candidate, 'search_candidate_watchlist', 'Save recommendation to watchlist')
    names = comparison_names(q, candidate)
    st.subheader('Reference vs. recommendation — radar comparison')
    scouting_tab, model_tab = st.tabs(['Scouting performance', 'Similarity-model features'])
    raw = raw_for_ui()
    with scouting_tab:
        t1, n1 = descriptive_percentiles(q, raw)
        t2, n2 = descriptive_percentiles(candidate, raw)
        a, b = shared_radar_tables(t1, t2)
        if len(a) >= 3:
            radar([a, b], names, key='recruitment_scouting_radar')
        else:
            st.info('Fewer than three shared scouting percentiles are available. Try the similarity-model features tab for a model-based comparison.')
        st.caption(f'{q.primary_position} · Each player is benchmarked against recorded profiles in their own season (900+ minutes; all covered competitions; {n1:,} and {n2:,} profiles). At least 10 finite peers per metric. Missing axes are omitted, never set to zero. Higher is not always better.')
    with model_tab:
        t1, n1 = percentile_profile(engine, q)
        t2, n2 = percentile_profile(engine, candidate)
        a, b = shared_radar_tables(t1, t2)
        if len(a) >= 3:
            radar([a, b], names, key='recruitment_model_radar')
        else:
            st.info('Fewer than three shared model percentiles are available for these seasons.')
        percentile_caption(q, n1)
        percentile_caption(candidate, n2)
        st.caption('This view uses the selected role’s similarity features (11 for Wingers). Percentile shapes are descriptive; the ranking is calculated from standardized feature distances, not from these percentile shapes.')
    rank = int(hits.loc[hits.player_id.eq(candidate.player_id), 'rank'].iloc[0])
    e = result.explanations.loc[result.explanations['rank'].eq(rank)].copy()
    e['feature'] = e['feature'].map(feature_label)
    e['Share of squared distance (%)'] = (e.distance_contribution * 100).round(2)
    active = e.loc[e.normalized_weight.gt(0)] if custom else e
    closest = active.sort_values('absolute_z_gap',kind='stable').head(3)
    largest = active.sort_values('weighted_squared_gap' if custom else 'absolute_z_gap',ascending=False,kind='stable').head(3)
    a,b = st.columns(2)
    with a:
        st.markdown('**Closest statistical features**')
        for row in closest.itertuples(): st.write(f'{row.feature} · gap {row.absolute_z_gap:.3f}')
    with b:
        st.markdown('**Largest weighted distance drivers**' if custom else '**Largest statistical differences**')
        for row in largest.itertuples(): st.write(f'{row.feature} · gap {row.absolute_z_gap:.3f}')
    st.markdown('**Contribution to squared distance**')
    contributions = e.sort_values('Share of squared distance (%)',ascending=False,kind='stable')
    st.plotly_chart(horizontal_figure(contributions.feature,[('Distance contribution',contributions['Share of squared distance (%)'])],
                    axis_title='Share of squared distance (%)',percentile=True),width='stretch')
    st.caption('Distance contributions describe squared statistical gaps, not causal importance. Exact matches have zero contribution. Smaller feature gaps indicate closer values, not necessarily stronger performance.')
    if custom:
        st.caption('Contribution = normalized weight × squared standardized gap / total weighted squared gap. Zero-weight features remain visible for context but contribute nothing.')
    with st.expander('Advanced statistics — standardized feature comparison'):
        st.plotly_chart(horizontal_figure(e.feature,[(names[0],e.reference_z),(names[1],e.candidate_z)],axis_title='Standardized value (z)'),width='stretch')
        detail_cols = ['feature','reference_z','candidate_z','absolute_z_gap','Share of squared distance (%)']
        if custom:
            e['Normalized weight (%)'] = e.normalized_weight * 100
            detail_cols += ['Normalized weight (%)','weighted_squared_gap']
        show_table(e[detail_cols].round(3).rename(columns={'feature':'Feature','reference_z':names[0]+' z','candidate_z':names[1]+' z','absolute_z_gap':'Absolute gap','weighted_squared_gap':'Weighted squared gap'}))


def _pair_comparison(engine, profiles):
    st.title('Player comparison')
    st.caption('Compare any recorded profiles in the same position, including different seasons or limited-minute samples. ML eligibility is not required.')
    pair = st.session_state.get(COMPARE_PAIR)
    if pair is not None:
        st.caption('Comparing two exact selected profiles. No minimum-minute filter is applied.')
        if st.button('Choose different comparison players', key='clear_watchlist_pair'):
            st.session_state.pop(COMPARE_PAIR, None)
            st.rerun()
        a, b = pair
        if find_profile(profiles, a) is None or find_profile(profiles, b) is None:
            st.warning('At least one saved profile is unavailable in the current scouting catalogue. Choose different players.')
            return
        role = a[3]
        left,right = st.columns(2)
    else:
        role = st.selectbox('Shared position', sorted(profiles.primary_position.unique()), key='compare_role')
        mins = st.number_input('Minimum recorded minutes for both players', min_value=1, value=1, step=50, key='compare_min_minutes')
        left,right = st.columns(2)
        with left: a = picker(profiles, 'compare_a', 'Reference profile', role, min_minutes=mins)
        with right: b = picker(profiles, 'compare_b', 'Comparison profile', role, min_minutes=mins)
    if a is None or b is None: return
    if a == b:
        st.info('Choose two different recorded profiles.'); return
    raw = raw_for_ui()
    ml_profiles=engine.profiles()
    q1, ready1 = resolve_display_profile(engine,ml_profiles,raw,a)
    q2, ready2 = resolve_display_profile(engine,ml_profiles,raw,b)
    with left:
        profile_card(q1)
        save_profile_button(q1, 'compare_left_watchlist')
    with right:
        profile_card(q2)
        save_profile_button(q2, 'compare_right_watchlist')
    if min(q1.minutes,q2.minutes)<900:
        st.warning('At least one player has fewer than 900 minutes in this role. Per-90 rates may be less representative of long-term performance; compare totals and exposure as well.')
    st.subheader(f'{role} — scouting performance comparison')
    scout1,n1=descriptive_percentiles(q1,raw)
    scout2,n2=descriptive_percentiles(q2,raw)
    names=comparison_names(q1,q2)
    comparison_report_panel(engine,q1,q2,raw,scout1,scout2,ready1,ready2,root=ROOT)
    if not scout1.empty and not scout2.empty:
        # Preserve every feature in the table; plot only axes with two finite percentiles.
        t1=scout1.set_index('Feature ID'); t2=scout2.set_index('Feature ID').reindex(t1.index)
        shared=t1.Percentile.notna() & t2.Percentile.notna()
        if shared.sum()>=3:
            radar_and_bars([t1.loc[shared].reset_index(),t2.loc[shared].reset_index()],names, key='pair_scouting_chart')
        else:
            st.caption('Fewer than three shared benchmarked metrics; the descriptive table remains available.')
        out=pd.DataFrame({'Feature':t1.Feature,
            names[0]+' · value':t1['Source feature value'],names[1]+' · value':t2['Source feature value'],
            names[0]+' · percentile':t1.Percentile,names[1]+' · percentile':t2.Percentile,
            names[0]+' · peer n':t1['Benchmark n'],names[1]+' · peer n':t2['Benchmark n'],
            'Interpretation':t1.Interpretation})
        show_table(out.round(3))
        st.caption(f'Raw per-metric midrank against the same role and each player’s own season: {n1:,} and {n2:,} recorded profiles with ≥900 minutes across covered leagues. Minimum 10 finite peers per metric. Missing statistics and insufficient peer cohorts stay blank. Higher is not always better.')
    else:
        st.info('Exact recorded-position source statistics are unavailable for at least one profile.')
    if ready1 and ready2:
        with st.expander('Similarity-model comparison (both profiles ML-ready)'):
            table,rms=compare_profiles(engine,a,b)
            st.metric('RMS distance (same position)',f'{rms:.4f}')
            t1,n1=percentile_profile(engine,q1);t2,n2=percentile_profile(engine,q2)
            percentile_caption(q1,n1);percentile_caption(q2,n2)
            radar_and_bars([t1,t2],names, key='pair_model_chart')
            table.Feature=table.Feature.map(feature_label)
            show_table(table.rename(columns={'Reference z':names[0]+' z','Comparison z':names[1]+' z'}).round(3))
    else:
        st.caption('Similarity distance and model radar are unavailable because one or both profiles lack ML eligibility. This does not restrict the scouting comparison.')


def comparison(engine, profiles):
    from src.scoutiq_advanced_comparison_ui import comparison_mode
    return comparison_mode(engine, profiles, _pair_comparison, picker=picker,
                           raw_loader=raw_for_ui, profile_card=profile_card,
                           save_profile_button=save_profile_button,
                           show_table=show_table, root=ROOT)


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
    st.sidebar.caption('Football intelligence · v4.5.3 Custom similarity weights')
    # The radio's widget-owned key must only be updated before instantiation.
    # open_profile() records a request rather than mutating 'nav' mid-run.
    apply_requested_navigation(st.session_state)
    page = st.sidebar.radio('Navigation', ['Overview','Player explorer','Player profile','Similar players','Player comparison','Recruitment search','Natural-language recruitment','Visual analysis', 'PCA player maps', 'Team statistical profiles', 'Shadow squads', 'Watchlists'], key='nav')
    if st.sidebar.button('Reload and verify local artifacts'):
        load_engine.clear()
        load_raw.clear()
        st.session_state.pop('nlrecruit_results', None)
        load_position_usage.clear()
        clear_team_cache()
    st.sidebar.warning('Local research only. Source rights unresolved. Do not deploy or publish player-level data.')
    try:
        engine = load_engine(str(ROOT))
    except Exception as exc:
        st.error('The local similarity artifacts could not be loaded or verified. The app will not use unverified data.')
        st.code(f'{type(exc).__name__}: {exc}', language=None)
        st.info('Confirm the corrected Notebook 20 completed, and verify data/processed/scoutiq_ml/nine_role_release_candidate/ and its fingerprint manifests. v3 remains available in streamlit_app.py.')
        st.stop()
    profiles = engine.profiles()
    st.caption(NOTICE)
    if page in ('Player explorer','Player profile','Player comparison','Recruitment search','Natural-language recruitment','Visual analysis', 'Shadow squads', 'Watchlists'):
        raw = raw_for_ui()
        if raw is None:
            st.warning('Full scouting catalogue unavailable; only indexed profiles can be selected until source artifacts are restored.')
        profiles = scouting_catalog(profiles, raw)
    if page == 'Natural-language recruitment':
        assistant_page(profiles, raw, open_profile, save_profile_button)
        return
    if page == 'Recruitment search':
        recruitment_criteria_page(profiles, raw, open_profile, save_profile_button)
        return
    if page == 'Shadow squads':
        shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)
        return
    if page == 'Team statistical profiles':
        team_page(engine, ROOT, open_profile, save_profile_button)
        return
    if page == 'PCA player maps':
        pca_page(engine, ROOT, open_profile, save_profile_button)
        return
    if page == 'Visual analysis':
        visual_page(profiles, raw, open_profile, save_profile_button)
        return
    if page == 'Watchlists':
        watchlists_page(engine, profiles, picker, open_profile, raw_for_ui, lambda: load_position_usage(str(ROOT)), ROOT)
        return
    {'Overview':overview,'Player explorer':explorer,'Player profile':full_profile,'Similar players':recruitment,'Player comparison':comparison}[page](engine, profiles)


if __name__ == '__main__':
    main()
