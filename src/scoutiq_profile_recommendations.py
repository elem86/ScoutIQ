"""Profile-local recommendations using the existing, read-only nine-role engine."""
from src.scoutiq_nine_role_app_support import profile_key
from src.scoutiq_nine_role_similarity import SearchFilters
from src.scoutiq_nine_role_navigation import REQUEST_KEY

FULL_REFERENCE = '_scoutiq_full_similarity_reference'


def profile_search_filters(row, min_minutes=900, top_k=10):
    """Use the selected season rather than silently substituting the latest year."""
    season = int(row.season_start)
    return SearchFilters(season_min=season, season_max=season,
                         min_minutes=min_minutes, top_k=top_k, exclude_ended=True)


def profile_recommendations(engine, row, *, ml_ready, min_minutes=900, top_k=10):
    """Descriptive-only references must never receive fabricated ML rankings."""
    if not ml_ready:
        return None
    return engine.search(*profile_key(row), profile_search_filters(row, min_minutes, top_k))


def request_full_search(state, key, filters):
    """Called in a widget callback; defer sidebar navigation until next render."""
    key = tuple(key)
    if len(key) != 4:
        raise ValueError('A four-part reference profile is required')
    state[FULL_REFERENCE] = key
    state['search_start'] = filters.season_min
    state['search_end'] = filters.season_max
    state['search_minutes'] = filters.min_minutes
    state['search_top'] = filters.top_k
    state['search_leagues'] = list(filters.leagues or ())
    state['search_age_on'] = filters.max_age is not None
    state['search_age'] = int(filters.max_age) if filters.max_age is not None else 22
    state['search_uncertain'] = filters.allow_uncertain
    state['search_ended'] = filters.exclude_ended
    state.pop('search_candidate', None)
    state[REQUEST_KEY] = 'Similar players'
