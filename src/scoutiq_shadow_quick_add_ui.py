"""Inline quick-add panels; no database calls until a scout opens a panel."""
import hashlib
import streamlit as st
from src.scoutiq_shadow_squads import SquadStore, PRIORITIES, slots, validate_plan
from src.scoutiq_shadow_quick_add import (snapshot, assigned_players, compatible_slots,
    add_empty, batch_preview, add_batch, persist)

ACTIVE = '_scoutiq_shadow_quick_active'
FLASH = '_scoutiq_shadow_quick_message'


def _token(value):
    return hashlib.sha256(repr(value).encode('utf-8')).hexdigest()[:20]


def _toggle(panel):
    if st.session_state.get(ACTIVE) == panel:
        st.session_state.pop(ACTIVE, None)
    else:
        st.session_state[ACTIVE] = panel


def _error(exc):
    if isinstance(exc, ValueError): st.warning(str(exc))
    else: st.warning(f'Shadow squad storage unavailable ({type(exc).__name__}). Check local workspace file access and disk space. Other scouting tools remain available.')


def _open(panel, label):
    msg = st.session_state.get(FLASH)
    if msg and msg[0] == panel:
        st.success(msg[1]); st.session_state.pop(FLASH, None)
    opened = st.session_state.get(ACTIVE) == panel
    st.button('Close shadow squad editor' if opened else label,
              on_click=_toggle, args=(panel,), key=panel+'_toggle')
    return opened


def _scenario(panel):
    store = SquadStore()
    try:
        rows = store.lists()
        if not rows:
            st.info('Create a scenario on the Shadow squads page first.'); return None
        names = {r['id']:r['name'] for r in rows}
        selected = st.selectbox('Shadow squad scenario', list(names),
            format_func=names.__getitem__, key=panel+'_scenario_'+_token(tuple(names)))
        row = store.get(selected)
        if not row:
            st.warning('Scenario no longer exists. Choose another scenario.'); return None
        plan = validate_plan(row['plan'])
    except Exception as exc:
        _error(exc); return None
    return store, row, plan, panel+'_'+str(selected)+'_'+str(row['revision'])


def _priority(plan, slot, key):
    current = plan['slots'][slot]['priority']
    return st.selectbox('Position recruitment priority', PRIORITIES,
        index=PRIORITIES.index(current), key=key+'_priority',
        help='This priority applies to the whole formation slot, not only this player.')


def _save(store, row, updated, panel, message):
    try:
        persist(store, row, updated)
    except Exception as exc:
        _error(exc)
    else:
        st.session_state.pop(ACTIVE, None)
        st.session_state[FLASH] = (panel, message)
        st.rerun()


def _slot_label(plan, slot, free):
    return f'{slot} · {slots(plan["formation"])[slot]["role"]} · {len(free[slot])} empty assignments'


def quick_add_button(row, key):
    """Render beside existing watchlist button. Stay on the source page on save."""
    try: p = snapshot(row)
    except (ValueError, TypeError, KeyError):
        # Do not break the source page or allow incomplete saved snapshots.
        st.button('Add to shadow squad', disabled=True, key=str(key)+'_shadow_invalid',
                  help='Exact player identity, recorded minutes and club are required.')
        return
    panel = 'shadow_quick_'+str(key)+'_'+_token(p['key'])
    if not _open(panel, 'Add to shadow squad'): return
    with st.container(border=True):
        st.caption(f'{p["name"]} · {p["key"][3]} · {p["key"][1]} · {p["club"]}')
        context = _scenario(panel)
        if not context: return
        store, row, plan, scope = context
        used = assigned_players(plan)
        if p['key'][2] in used:
            slot,tier,_ = used[p['key'][2]]
            st.info(f'This player is already assigned to {slot} — {tier}. Manage the existing assignment in Shadow squads.'); return
        free = compatible_slots(plan,p['key'][3])
        if not free:
            st.info('No compatible empty formation assignment in this scenario. Choose a different scenario or edit its formation.'); return
        slot = st.selectbox('Formation position', list(free),
            format_func=lambda s:_slot_label(plan,s,free), key=scope+'_slot')
        tiers = free[slot]
        default = next((t for t in tiers if t.startswith('Target')), tiers[0])
        tier = st.selectbox('Assignment',tiers,index=tiers.index(default),key=scope+'_'+slot+'_tier')
        priority = _priority(plan,slot,scope+'_'+slot)
        st.caption('Only empty assignments are offered. Existing players and position notes will not be overwritten.')
        if st.button('Save to shadow squad',key=scope+'_'+slot+'_'+tier+'_save'):
            try: updated=add_empty(plan,slot,tier,p,priority=priority)
            except ValueError as exc: _error(exc)
            else: _save(store,row,updated,panel,f'Added {p["name"]} to {row["name"]} — {slot}, {tier}.')


def batch_add_button(results, key):
    """Select up to three candidates from current results, in one atomic update."""
    players={}
    for _,r in results.iterrows():
        try: p=snapshot(r)
        except (ValueError, TypeError, KeyError): continue
        players[p['key']]=p
    if not players: return
    panel='shadow_batch_'+str(key)
    if not _open(panel,'Add multiple results to shadow squad'): return
    with st.container(border=True):
        context=_scenario(panel)
        if not context: return
        store,row,plan,scope=context
        used=assigned_players(plan)
        layout=slots(plan['formation'])
        eligible={k:p for k,p in players.items() if k[2] not in used}
        free={s:tiers for role in {k[3] for k in eligible}
              for s,tiers in compatible_slots(plan,role,targets_only=True).items()}
        free={s:free[s] for s in layout if s in free}
        if not free:
            st.info('No compatible empty target slots for these results. Choose another scenario or edit its assignments.'); return
        slot=st.selectbox('Target position',list(free),format_func=lambda s:_slot_label(plan,s,free),
            key=scope+'_slot_'+_token(tuple(free)))
        opts={k:p for k,p in eligible.items() if k[3]==layout[slot]['role']}
        def label(k):
            p=opts[k]; return f'{p["name"]} · {p["club"]} · {k[0]} {k[1]} · ID {k[2]}'
        chosen=st.multiselect('Recruitment targets (in assignment order)',list(opts),format_func=label,
            max_selections=len(free[slot]),key=scope+'_'+slot+'_players_'+_token(tuple(opts)))
        priority=_priority(plan,slot,scope+'_'+slot)
        if not chosen:
            st.caption('Select candidates to fill the next empty Target 1–3 assignments in this position.'); return
        picks=[opts[k] for k in chosen]
        try: preview=batch_preview(plan,slot,picks)
        except ValueError as exc: _error(exc); return
        st.dataframe([{'Assignment':tier,'Player':p['name'],'Season':p['key'][1], 'Club':p['club']} for tier,p in preview],hide_index=True,width='stretch')
        st.caption('All selected targets will be saved together. First-choice, backup and existing targets stay unchanged.')
        if st.button('Save selected targets',key=scope+'_'+slot+'_save_'+_token(tuple(chosen))):
            try: updated=add_batch(plan,slot,picks,priority=priority)
            except ValueError as exc: _error(exc)
            else: _save(store,row,updated,panel,f'Added {len(picks)} targets to {row["name"]} — {slot}.')

# scoutiq-standalone-sqlite-v1
