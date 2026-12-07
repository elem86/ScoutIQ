"""Watchlist page, deliberately isolated from core scouting and ML calculations."""
import pandas as pd
import streamlit as st
from src.scoutiq_reports_ui import shortlist_report_panel
from src.scoutiq_watchlists import WatchlistStore, PRIORITIES, STATUSES, entry_key, compare_pair, find_profile
from src.scoutiq_watchlist_navigation import PENDING_SAVE, request_comparison
from src.scoutiq_nine_role_app_support import profile_key, profile_label, season_label, league_label


def report_error(exc):
    # Do not display raw connection strings or credentials in the app.
    if isinstance(exc, ValueError):
        st.error(str(exc))
    elif type(exc).__name__ == 'UniqueViolation':
        st.error('A watchlist with that name already exists.')
    else:
        st.error(f'Watchlist database operation failed ({type(exc).__name__}). Check PostgreSQL, connection settings, and schema permissions. Other scouting pages remain available.')


def flash(message):
    st.session_state['_watchlist_flash'] = message
    st.rerun()


def watchlists_page(engine, profiles, picker, open_profile, raw_loader, usage_loader, root):
    st.title('Recruitment watchlists')
    st.caption('Local single-user workspace. Save exact competition, season, player and recorded position; notes and priorities persist in PostgreSQL. No ML eligibility requirement.')
    store = WatchlistStore()
    if '_watchlist_flash' in st.session_state:
        st.success(st.session_state.pop('_watchlist_flash'))
    with st.expander('Database setup', expanded=False):
        st.caption('Start local PostgreSQL. Connection uses PGHOST, PGPORT, PGDATABASE, PGUSER and libpq credentials (e.g. PGPASSWORD). Defaults: localhost:5432, scoutiq, postgres. No password is saved by ScoutIQ.')
        if st.button('Initialize watchlist tables', key='wl_init'):
            try:
                store.initialize()
            except Exception as exc:
                report_error(exc)
            else:
                flash('Watchlist schema is ready.')
    try:
        lists = store.lists()
    except Exception as exc:
        report_error(exc)
        st.info('First use: configure your PostgreSQL connection, then open Database setup and initialize the watchlist tables.')
        return
    with st.form('wl_create'):
        name = st.text_input('New watchlist name', max_chars=100)
        create = st.form_submit_button('Create watchlist')
    if create:
        try:
            new = store.create(name)
        except Exception as exc:
            report_error(exc)
        else:
            st.session_state['_wl_next_list'] = new['id']
            flash('Watchlist created.')
    if not lists:
        st.info('Create your first watchlist above. A pending player selection will be retained.')
        return
    # Keep selectbox labels independent of mutable entry counts. Streamlit may
    # retain the previous formatted label for a selected option across reruns.
    # Counts are rendered as ordinary text from fresh queries, not widget labels.
    options = {int(r['id']):str(r['name']) for r in lists}
    next_id = st.session_state.pop('_wl_next_list',None)
    if next_id in options:
        st.session_state['wl_selected'] = next_id
    elif st.session_state.get('wl_selected') not in options:
        st.session_state['wl_selected'] = next(iter(options))
    list_id = st.selectbox('Active watchlist', list(options), format_func=options.__getitem__, key='wl_selected')
    active = next(r for r in lists if r['id']==list_id)
    st.caption(f"{int(active['entry_count']):,} saved profiles in this watchlist")
    with st.expander('Manage watchlist'):
        with st.form(f'wl_rename_{list_id}'):
            rename = st.text_input('Watchlist name', value=active['name'], max_chars=100)
            renamed = st.form_submit_button('Rename watchlist')
        if renamed:
            try:
                result = store.rename(list_id,rename)
                if not result: raise ValueError('Watchlist no longer exists')
            except Exception as exc: report_error(exc)
            else: flash('Watchlist renamed.')
        confirm = st.checkbox('Confirm deletion of this watchlist and all its saved entries and notes', key=f'wl_confirm_delete_{list_id}')
        if st.button('Delete watchlist', disabled=not confirm, key=f'wl_delete_{list_id}'):
            try: store.delete(list_id)
            except Exception as exc: report_error(exc)
            else: flash('Watchlist deleted.')
    pending = st.session_state.get(PENDING_SAVE)
    with st.container(border=True):
        st.subheader('Add a player profile')
        if pending is not None:
            key = pending
            if st.button('Clear pending selection',key='wl_clear_pending'):
                st.session_state.pop(PENDING_SAVE,None); st.rerun()
        else:
            key = picker(profiles,'wl_add','Choose a recorded profile')
        if key is not None:
            row = find_profile(profiles,key)
            if row is None:
                st.warning('This exact profile is not currently available in the local catalogue. It cannot be saved from another season or position.')
            else:
                st.write(profile_label(row))
                if st.button('Save to active watchlist',key='wl_add_commit'):
                    try:
                        saved = store.add(list_id,profile_key(row),str(row.player),str(row.profile_last_team),int(row.minutes))
                    except Exception as exc: report_error(exc)
                    else:
                        st.session_state.pop(PENDING_SAVE,None)
                        flash('Profile saved.' if saved else 'Profile already saved; existing notes preserved.')
    try:
        entries = store.entries(list_id)
    except Exception as exc:
        report_error(exc); return
    st.subheader(f"{active['name']} — {len(entries)} saved profiles")
    shortlist_report_panel(active,entries,engine,raw_loader,usage_loader,root)
    if not entries:
        st.info('No saved players yet. Add one from this page, Player Explorer, Player Profile or Similar Players.'); return
    table = pd.DataFrame([{'Player':e['player_name'],'Club at save':e['last_team'],'Competition':league_label(e['comp']),
                           'Season':season_label(2000+int(e['season'][:2])),'Position':e['position'],
                           'Minutes at save':e['minutes'],'Priority':e['priority'],'Status':e['status']} for e in entries])
    st.dataframe(table,hide_index=True,width='stretch')
    entry_options = {e['id']:f"{e['player_name']} · {e['position']} · {e['season']} · {e['comp']} · ID {e['player_id']}" for e in entries}
    entry_widget = f'wl_entry_{list_id}'
    if st.session_state.get(entry_widget) not in entry_options:
        st.session_state[entry_widget] = next(iter(entry_options))
    entry_id = st.selectbox('Inspect saved profile',list(entry_options),format_func=entry_options.__getitem__,key=entry_widget)
    entry = next(e for e in entries if e['id']==entry_id)
    k=entry_key(entry)
    row = find_profile(profiles,k)
    if row is None:
        st.warning('Saved profile no longer exists in the current local artefacts. Its snapshot and notes are retained; profile navigation is unavailable.')
    else:
        st.button('Open player profile',on_click=open_profile,args=(k,),key='wl_open_profile')
        from src.scoutiq_shadow_quick_add_ui import quick_add_button
        quick_add_button(row, 'watchlist_inspected_profile')
    with st.form(f'wl_edit_{list_id}_{entry_id}'):
        a,b=st.columns(2)
        priority=a.selectbox('Recruitment priority',PRIORITIES,index=PRIORITIES.index(entry['priority']))
        status=b.selectbox('Evaluation status',STATUSES,index=STATUSES.index(entry['status']))
        notes=st.text_area('Scouting notes',value=entry['notes'],max_chars=10000,height=140)
        update=st.form_submit_button('Save notes and status')
    if update:
        try:
            if store.update(list_id,entry_id,priority,status,notes)!=1: raise ValueError('Saved entry no longer exists')
        except Exception as exc: report_error(exc)
        else: flash('Notes and status saved.')
    confirmed=st.checkbox('Confirm removal of this saved profile and its notes',key=f'wl_confirm_remove_{entry_id}')
    if st.button('Remove saved profile',disabled=not confirmed,key=f'wl_remove_{entry_id}'):
        try: store.remove(list_id,entry_id)
        except Exception as exc: report_error(exc)
        else: flash('Profile removed.')
    st.subheader('Compare shortlisted profiles')
    if row is None:
        st.caption('Choose an available saved profile first.'); return
    same_role = {e['id']:entry_options[e['id']] for e in entries if e['id']!=entry_id and e['position']==entry['position'] and find_profile(profiles,entry_key(e)) is not None}
    if not same_role:
        st.caption('Save another available profile in the same recorded position to compare.'); return
    other_widget = f'wl_other_{entry_id}'
    if st.session_state.get(other_widget) not in same_role:
        st.session_state[other_widget] = next(iter(same_role))
    other_id = st.selectbox('Compare with',list(same_role),format_func=same_role.__getitem__,key=other_widget)
    other = next(e for e in entries if e['id']==other_id)
    pair=compare_pair(k,entry_key(other))
    st.button('Open player comparison',on_click=request_comparison,args=(st.session_state,*pair),key='wl_compare')
    from src.scoutiq_advanced_comparison import request_group_comparison
    st.markdown('**Advanced comparison (up to five profiles)**')
    group_ids = st.multiselect('Add up to four same-position saved profiles', list(same_role),
                              format_func=same_role.__getitem__, max_selections=4,
                              key=f'wl_group_{entry_id}')
    group = [k] + [entry_key(e) for eid in group_ids for e in entries if e['id']==eid]
    st.button('Open advanced comparison', disabled=len(group)<2,
              on_click=request_group_comparison, args=(st.session_state, group),
              key=f'wl_group_compare_{entry_id}')
