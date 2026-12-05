"""Pure session-state navigation for ScoutIQ Streamlit v4.

The sidebar radio owns the ``nav`` key. Never mutate that key after the
radio has been instantiated within a run. Queue navigation and consume it
before the radio is rendered on the next run. Role switches use on_change.
"""

PROFILE_PAGE = 'Player profile'
REQUEST_KEY = '_scoutiq_requested_navigation'


def _profile_key(key):
    key = tuple(key)
    if len(key) != 4:
        raise ValueError('A profile requires comp, season, player_id and position')
    return key


def selector_key_for_profile(key):
    comp, season, player_id, _ = _profile_key(key)
    return f'profile_role_{comp}_{season}_{player_id}'


def request_profile(state, key):
    """Select an exact profile; defer sidebar radio mutation to the next run."""
    key = _profile_key(key)
    state['opened_profile'] = key
    state[selector_key_for_profile(key)] = key
    state[REQUEST_KEY] = PROFILE_PAGE


def role_selected(state, selector_key):
    """Called by the position selectbox on_change, ahead of the next render."""
    key = state[selector_key]
    if selector_key_for_profile(key) != selector_key:
        raise ValueError('Position change did not match the selector player-season')
    request_profile(state, key)


def apply_requested_navigation(state):
    """Call before constructing st.sidebar.radio(key='nav') in every run."""
    requested = state.pop(REQUEST_KEY, None)
    if requested is not None:
        state['nav'] = requested
