"""Widget-safe routing for saving and comparing exact profiles."""
from src.scoutiq_nine_role_navigation import REQUEST_KEY
from src.scoutiq_watchlists import validate_key, compare_pair

PENDING_SAVE = '_scoutiq_watchlist_pending_save'
COMPARE_PAIR = '_scoutiq_watchlist_compare_pair'


def request_save(state, key):
    state[PENDING_SAVE] = validate_key(key)
    state[REQUEST_KEY] = 'Watchlists'


def request_comparison(state, a, b):
    state[COMPARE_PAIR] = compare_pair(a,b)
    state['_scoutiq_pair_compare_requested'] = True
    state.pop('_scoutiq_group_compare_request', None)
    state[REQUEST_KEY] = 'Player comparison'
