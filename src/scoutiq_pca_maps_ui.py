"""Streamlit page for the saved role-specific PCA projections."""
from pathlib import Path
import pandas as pd
import streamlit as st
from src.scoutiq_pca_maps import (
    ROLE, SPLITS, validate_role, filter_profiles, map_data, cluster_summary,
    training_diagnostics, verify_projection_match, scatter_figure, profile_key, component_descriptions,
)
from src.scoutiq_nine_role_app_support import profile_label, league_label, season_label, feature_label
from src.scoutiq_nine_role_similarity import RELEASE_SUBDIR, SIM_SUBDIR, SOURCE_FILES
from src.scoutiq_similarity import verify_fingerprints

CONFIG = {'displaylogo': False, 'toImageButtonOptions': {
    'format': 'png', 'filename': 'scoutiq_pca_map', 'scale': 2}}


def component_label(c):
    return 'PC' + str(int(c.split('_')[1]))


@st.cache_data(show_spinner=False)
def _original_index(root, stamp):
    """Read only fingerprint-verified Notebook 19A data; never deserialize models."""
    data = Path(root) / 'data' / 'processed'
    verify_fingerprints(data, data / RELEASE_SUBDIR / 'nine_role_release_source_fingerprints.csv', SOURCE_FILES)
    return (pd.read_parquet(data / SIM_SUBDIR / 'nine_role_similarity_index.parquet'),
            pd.read_csv(data / SIM_SUBDIR / 'nine_role_similarity_feature_registry.csv'))


def original_diagnostics(root, release, role):
    data = Path(root) / 'data' / 'processed'
    paths = [data / SIM_SUBDIR / 'nine_role_similarity_index.parquet',
             data / SIM_SUBDIR / 'nine_role_similarity_feature_registry.csv',
             data / RELEASE_SUBDIR / 'nine_role_release_source_fingerprints.csv']
    stamp = tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in paths)
    source, registry = _original_index(str(root), stamp)
    source = source.loc[source[ROLE].eq(role)].copy()
    verify_projection_match(release, source, role)
    return training_diagnostics(source, registry, role)


def pca_page(engine, root, open_profile, save_profile_button):
    st.title('PCA player maps')
    st.caption('Saved positional PCA coordinates and archetypes. Each point is an exact competition–season–player–position profile. PCA is a descriptive projection, not a talent or recruitment ranking.')
    role = st.selectbox('Recorded position', list(engine.roles), key='pca_role')
    release = engine.role_table(role)
    try:
        pcs = validate_role(release, role)
    except ValueError as exc:
        st.warning(str(exc)); return
    if role == 'Winger':
        st.info('This map uses the original 8-feature merged-Winger PCA and preserved cluster assignments, not the later 11-feature similarity space.')
    k = 'pca_' + role
    diagnostics = None
    diagnostic_error = None
    try:
        diagnostics = original_diagnostics(root, release, role)
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        diagnostic_error = str(exc)
    variance = dict(zip(diagnostics[0].component, diagnostics[0].explained_pct)) if diagnostics is not None else None
    descriptions = component_descriptions(diagnostics[0], diagnostics[1], feature_label) if diagnostics is not None else {}
    def readable(c):
        return descriptions[c]['label'] if c in descriptions else component_label(c) + ' · statistical meaning unavailable'
    left, right = st.columns(2)
    x = left.selectbox('Horizontal playing-style dimension', pcs, format_func=readable, key=k+'_x')
    choices = [c for c in pcs if c != x]
    y = right.selectbox('Vertical playing-style dimension', choices, format_func=readable, key=k+'_y_'+x)
    st.caption('Choose which statistical patterns to explore. Names show the two largest absolute PCA feature coefficients; each dimension also combines other statistics. Neither end means better performance.')
    if descriptions:
        with st.expander('What do the selected axes mean?', expanded=True):
            for col, c in zip(st.columns(2), (x, y)):
                if c not in descriptions:
                    continue
                d = descriptions[c]
                with col:
                    st.markdown('**'+('Horizontal' if c == x else 'Vertical')+' — '+d['short']+'**')
                    st.write('Positive side: '+(', '.join(d['positive']) or 'No positive coefficients'))
                    st.write('Negative side: '+(', '.join(d['negative']) or 'No negative coefficients'))
            st.caption('These are the strongest signed coefficients, not guarantees about an individual player. A positive coefficient raises the axis score when its standardized feature rises, holding other features fixed; a negative coefficient lowers it. Signs are arbitrary.')
    else:
        st.warning('Readable component descriptions are unavailable because the original PCA diagnostics could not be verified. The saved coordinates remain available; no football labels are guessed.')
    seasons = release[['season', 'season_start']].drop_duplicates().sort_values('season_start', ascending=False)
    season_names = dict(zip(seasons.season.astype(str), seasons.season_start))
    leagues = sorted(release.comp.unique())
    cluster_names = release.groupby('cluster_id', observed=True).archetype.first().to_dict()
    clusters = sorted(cluster_names)
    with st.expander('Map filters', expanded=True):
        a,b = st.columns(2)
        selected_seasons = a.multiselect('Seasons', list(season_names), default=list(season_names)[:1],
            format_func=lambda s: season_label(season_names[s]), key=k+'_seasons')
        selected_leagues = b.multiselect('Competitions', leagues, default=leagues, format_func=league_label, key=k+'_leagues')
        a,b = st.columns(2)
        selected_clusters = a.multiselect('Archetypes', clusters, default=clusters,
            format_func=lambda c: str(cluster_names[c]), key=k+'_clusters')
        selected_splits = b.multiselect('Model population', list(SPLITS), default=list(SPLITS),
            format_func=lambda s: {'train':'Historical training','holdout':'Holdout','emerging':'Emerging (450–899 min)'}[s], key=k+'_splits')
        a,b,c = st.columns(3)
        mins = a.number_input('Minimum positional minutes', min_value=450, value=900, step=50, key=k+'_mins')
        age_on = b.checkbox('Limit season-start age', key=k+'_age_on')
        age = b.number_input('Maximum age', min_value=15, max_value=60, value=23, key=k+'_age') if age_on else None
        ended = c.checkbox('Exclude known ended careers', value=False, key=k+'_ended')
        st.caption('Empty selections show no profiles. An age filter excludes unknown ages and uncertain age ranges that extend past the limit.')
    filtered = filter_profiles(release, seasons=selected_seasons, leagues=selected_leagues,
        splits=selected_splits, clusters=selected_clusters, min_minutes=int(mins), max_age=age, exclude_ended=ended)
    if filtered.empty:
        st.info('No profiles match these filters.'); return
    data = map_data(filtered, x, y)
    if data.empty:
        st.info('No finite saved coordinates match these filters.'); return
    a,b,c = st.columns(3)
    a.metric('Plotted profiles', f'{len(data):,}')
    b.metric('Distinct players', f'{data.player_id.nunique():,}')
    c.metric('Represented archetypes', data.cluster_id.nunique())
    st.caption(f'{len(data):,} of {len(filtered):,} filtered profiles plotted. Profiles without finite coordinates are omitted. Only complete-case ML profiles are eligible for this map.')
    color = st.radio('Color points by', ['Archetype','Competition','Model population'], horizontal=True, key=k+'_color')
    search = st.text_input('Find players to highlight or inspect', key=k+'_search')
    candidates = data.loc[data.player.astype('string').str.contains(search.strip(),case=False,regex=False,na=False)] if search.strip() else data
    # Keep the full map visible while searching exact profile selections.
    opts = {profile_key(r): profile_label(r) for _,r in candidates.iterrows()}
    # Changing filters/search may invalidate previously selected widgets. Scope by role and search; remove stale choices before creating widgets.
    hkey = k+'_highlights'
    ikey = k+'_inspect'
    if hkey in st.session_state:
        old = st.session_state[hkey]
        valid = [v for v in old if v in opts]
        if valid != old: st.session_state[hkey] = valid
    if ikey in st.session_state and st.session_state[ikey] not in opts:
        st.session_state[ikey] = None
    highlights = st.multiselect('Highlight up to ten exact profiles', list(opts), format_func=opts.__getitem__,
                                max_selections=10, key=hkey)
    if x in (variance or {}) and y in variance:
        st.caption(f'Selected axes explain {variance[x]+variance[y]:.1f}% of the original training feature variance. Other dimensions are omitted.')
    fig = scatter_figure(data, x, y, color={'Archetype':'archetype','Competition':'comp','Model population':'split'}[color],
                         highlights=highlights, variance=variance, axis_labels={c:d['label'] for c,d in descriptions.items()})
    st.plotly_chart(fig, width='stretch', config=CONFIG, key=k+'_chart')
    st.caption('Zoom or pan to explore; use the camera icon for a local PNG. Points close in two dimensions are not necessarily close in the full similarity space. Clusters may overlap in this projection.')
    chosen = st.selectbox('Inspect a plotted profile', list(opts), index=None, format_func=opts.__getitem__, key=ikey)
    if chosen is not None and chosen in opts:
        row = next(r for _,r in candidates.iterrows() if profile_key(r)==chosen)
        a,b = st.columns(2)
        with a: st.button('Open player profile', on_click=open_profile, args=(chosen,), key=k+'_open')
        with b: save_profile_button(row, k+'_save')
    st.subheader('Archetype distribution in the displayed map')
    summary = cluster_summary(data)
    st.dataframe(summary.rename(columns={'cluster_id':'Cluster','archetype':'Archetype','profiles':'Profiles',
        'distinct_players':'Distinct players','median_minutes':'Median positional minutes','profile_share_pct':'Profile share (%)'}),
        hide_index=True,width='stretch',column_config={'Profile share (%)':st.column_config.NumberColumn(format='%.1f')})
    st.caption('Shares count records, not unique players. The same player can appear in several seasons or competitions.')
    with st.expander('Original PCA variance and feature weights', expanded=False):
        if diagnostics is None:
            st.warning('Original training artifacts or consistency checks are unavailable. The verified saved map remains usable; no estimated loadings are substituted.')
            st.caption(diagnostic_error or 'Diagnostic unavailable.')
        else:
            v, weights, means = diagnostics
            st.dataframe(v.assign(component=v.component.map(lambda c: descriptions[c]['short'] if c in descriptions else component_label(c))).rename(columns={'component':'Component','explained_pct':'Explained variance (%)','cumulative_pct':'Cumulative variance (%)'}).round(2), hide_index=True,width='stretch')
            st.caption('Signed PCA component coefficients recovered algebraically from the original saved training feature matrix and coordinates; reconstruction and orthogonality checks passed. Signs are arbitrary and do not indicate quality.')
            w = weights[['feature',x,y]].copy()
            w['magnitude'] = w[[x,y]].abs().max(axis=1)
            st.dataframe(w.sort_values('magnitude',ascending=False).drop(columns='magnitude').assign(feature=lambda t:t.feature.map(feature_label)).rename(columns={'feature':'Standardized source feature',x:component_label(x),y:component_label(y)}).round(4),hide_index=True,width='stretch')
            st.subheader('Historical training archetype characteristics')
            means = means.copy()
            means.insert(1,'Archetype',means.cluster_id.map(cluster_names))
            st.dataframe(means.round(3),hide_index=True,width='stretch')
            st.caption('Mean standardized feature values within each historical training archetype; these are descriptive group averages, not necessarily the fitted K-means centroids. Current map filters do not change the original models or these training statistics.')
    with st.expander('Plotted exact-profile coordinates'):
        cols = ['player','profile_last_team','comp','season','player_id',ROLE,'minutes','archetype','split',x,y]
        if 'assignment_warning' in data: cols.append('assignment_warning')
        st.dataframe(data[cols].rename(columns={x:component_label(x),y:component_label(y)}),hide_index=True,width='stretch')
    st.caption('Local research only. Archetypes require independent scouting validation; source data rights remain unresolved. Do not publish player-level exports.')
