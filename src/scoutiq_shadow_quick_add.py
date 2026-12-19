"""Add exact profiles to empty shadow-squad assignments, with optimistic locking."""
import math
from numbers import Real
from src.scoutiq_shadow_squads import (TIERS, PRIORITIES, assign, exact_key,
    validate_plan, slots, slot_notes, clean_text)

TARGETS = TIERS[2:]


def snapshot(row):
    """Same exact profile identity as the existing catalogue; no inferred roles."""
    key = exact_key((str(row['comp']), str(row['season']), row['player_id'],
                     str(row['position_group_observed'])))
    minutes = row['minutes']
    if (isinstance(minutes, bool) or not isinstance(minutes, Real) or
            not math.isfinite(minutes) or minutes <= 0 or int(minutes) != minutes):
        raise ValueError('Profile needs valid positive recorded minutes.')
    return {'key': key, 'name': clean_text(row['player'], 300, required=True),
            'club': clean_text(row['profile_last_team'], 300, required=True),
            'minutes': int(minutes)}


def assigned_players(plan):
    validate_plan(plan)
    return {tuple(p['key'])[2]: (s,t,p['name'])
            for s,v in plan['slots'].items() for t,p in v['assignments'].items()}


def compatible_slots(plan, role, *, targets_only=False):
    validate_plan(plan)
    tiers = TARGETS if targets_only else TIERS
    return {s: tuple(t for t in tiers if t not in plan['slots'][s]['assignments'])
            for s,l in slots(plan['formation']).items() if l['role'] == role
            and any(t not in plan['slots'][s]['assignments'] for t in tiers)}


def add_empty(plan, slot, tier, player, *, priority=None):
    validate_plan(plan)
    k = exact_key(player['key'])
    if tier not in compatible_slots(plan, k[3]).get(slot, ()):
        raise ValueError('Choose an empty assignment in a compatible formation slot.')
    if k[2] in assigned_players(plan):
        raise ValueError('This player already occupies an assignment in this scenario.')
    out = assign(plan, slot, tier, k, player['name'], player['club'], player['minutes'])
    if priority is not None:
        out = slot_notes(out, slot, priority, out['slots'][slot]['requirements'])
    return out


def batch_preview(plan, slot, players):
    """Allocate empty target tiers in selection order; no implicit replacements."""
    validate_plan(plan)
    if not players or len(players) > len(TARGETS):
        raise ValueError('Choose one to three recruitment targets.')
    keys = [exact_key(p['key']) for p in players]
    if len({k[2] for k in keys}) != len(keys):
        raise ValueError('Choose at most one historical profile per player.')
    if len({k[3] for k in keys}) != 1:
        raise ValueError('Batch targets must share the recorded role of one slot.')
    if any(k[2] in assigned_players(plan) for k in keys):
        raise ValueError('A selected player is already assigned in this scenario.')
    free = compatible_slots(plan, keys[0][3], targets_only=True).get(slot, ())
    if len(players) > len(free):
        raise ValueError('Not enough empty target assignments in this slot.')
    return list(zip(free, players))


def add_batch(plan, slot, players, *, priority=None):
    out = plan
    for tier,p in batch_preview(plan, slot, players):
        out = add_empty(out, slot, tier, p, priority=priority)
    return out


def persist(store, row, updated):
    """One CAS write for the whole operation. Do not retry a stale edit silently."""
    return store.save(row['id'], row['revision'], row['name'], updated)
