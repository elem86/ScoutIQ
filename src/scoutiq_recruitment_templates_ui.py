"""Add saved searches to the existing Recruitment Search page."""
import streamlit as st
from src.scoutiq_recruitment_templates import (RecruitmentTemplateStore, built_in_templates,
    resolve_settings, widget_values, validate_settings, with_policy)
from src.scoutiq_nine_role_app_support import feature_label, league_label

PREFIX='recruitment_templates_'
FLASH=PREFIX+'flash'


def _flash(kind,message):
    st.session_state[FLASH]=(kind,message)


def _load(settings,profiles,raw):
    # Callback runs before the recruitment widgets are instantiated.
    try:
        resolved,year=resolve_settings(settings,profiles,raw)
        values=widget_values(resolved,year)
    except (ValueError,TypeError,KeyError) as exc:
        _flash('warning',f'Cannot load search: {exc}. Existing filters were not changed.'); return
    st.session_state.update(values)
    _flash('success','Search loaded into the controls below. Results are recalculated from current evidence.')


def _action(method,*args,success):
    try:
        result=method(*args)
        if result is None or result==0:
            # initialize intentionally returns no row; it is handled separately.
            _flash('warning','Saved search no longer exists. Refresh the list and try again.')
        else: _flash('success',success)
    except ValueError as exc: _flash('warning',str(exc))
    except Exception as exc:
        if getattr(exc,'sqlstate',None)=='23505': _flash('warning','A saved search with this name already exists. Choose a different name.')
        else: _flash('error',f'Saved search operation failed ({type(exc).__name__}). Check the local PostgreSQL connection and initialization.')


def _initialize(store):
    try: store.initialize(); _flash('success','Saved search storage initialized.')
    except Exception as exc: _flash('error',f'Initialization failed ({type(exc).__name__}). Check local PostgreSQL permissions and connection.')


def _rename_or_duplicate(store,template_id,duplicate):
    name=st.session_state.get(PREFIX+'manage_name','')
    _action(store.duplicate if duplicate else store.rename,template_id,name,
            success='Saved search duplicated.' if duplicate else 'Saved search renamed.')


def _delete(store,template_id):
    if not st.session_state.get(PREFIX+f'confirm_delete_{template_id}',False):
        _flash('warning','Confirm deletion first.'); return
    _action(store.delete,template_id,success='Saved search deleted.')
    st.session_state[PREFIX+f'confirm_delete_{template_id}']=False


def _save(store,settings,template_id=None):
    try:
        policy=st.session_state.get(PREFIX+'save_policy','fixed')
        settings=with_policy(settings,policy)
    except ValueError as exc: _flash('warning',str(exc)); return
    if template_id is None:
        _action(store.create,st.session_state.get(PREFIX+'save_name',''),settings,success='Current recruitment search saved.')
    else:
        if not st.session_state.get(PREFIX+f'confirm_update_{template_id}',False):
            _flash('warning','Confirm replacement of the selected saved search first.'); return
        _action(store.update_settings,template_id,settings,success='Saved search settings updated.')
        st.session_state[PREFIX+f'confirm_update_{template_id}']=False


def _summary(s):
    try: s=validate_settings(s)
    except (ValueError,TypeError,KeyError):
        st.warning('Unsupported or invalid saved settings. You may rename or delete this entry, but cannot load it.'); return
    season='Latest available for this position' if s['season_policy']=='latest' else s['season']
    age='No age limit' if s['max_age'] is None else f"Maximum age {s['max_age']}"
    leagues='All currently covered competitions' if s['leagues'] is None else (', '.join(map(league_label,s['leagues'])) or 'No competitions selected')
    st.caption(f"{s['role']} · {season} · {s['min_minutes']:,}+ minutes · {age} · {leagues}")
    st.caption(f"{s['mode']} · {s['top_k']} results · {len(s['criteria'])} mandatory requirements")
    if s['criteria']:
        st.write('Requirements: '+' · '.join(f"{feature_label(c['metric'])}: {c['direction']} {c['percent']}%" for c in s['criteria']))
    if s['preferences']:
        total=sum(p['weight'] for p in s['preferences'])
        st.dataframe([{'Metric':feature_label(p['metric']),'Direction':p['direction'] if p['direction']!='target' else f"Target {p['low']}–{p['high']}", 'Importance':p['weight'],'Normalized (%)':round(100*p['weight']/total,1)} for p in s['preferences']],hide_index=True,width='stretch')
    st.caption('These are configurable scouting priorities, not validated ability scores or predictions.')


def template_panel(profiles,raw):
    """Render before search controls. Return saved rows only when storage is usable."""
    flash=st.session_state.pop(FLASH,None)
    if flash: getattr(st,flash[0])(flash[1])
    with st.expander('Recruitment templates & saved searches',expanded=False):
        st.markdown('**Built-in recruitment templates**')
        st.caption('Nine editable starting points, one for each recorded position. They use the latest covered season for the selected role. Weights and age limits are illustrative, not learned.')
        presets=built_in_templates()
        chosen=st.selectbox('Choose a built-in template',list(presets),key=PREFIX+'preset')
        _summary(presets[chosen])
        st.button('Load built-in template',key=PREFIX+'load_preset',on_click=_load,args=(presets[chosen],profiles,raw))
        st.divider()
        st.markdown('**Your saved searches**')
        if not st.checkbox('Enable saved searches (local PostgreSQL)',key=PREFIX+'enabled'):
            st.caption('Built-in templates work without a database. Enable local storage to save and manage your own searches.'); return None
        store=RecruitmentTemplateStore()
        st.button('Initialize saved search storage',key=PREFIX+'initialize',on_click=_initialize,args=(store,))
        try: rows=store.lists()
        except Exception as exc:
            st.warning(f'Saved searches unavailable ({type(exc).__name__}). Initialize the table once and check your PostgreSQL environment. Recruitment search still works.'); return None
        if not rows:
            st.info('No saved searches yet. Configure a search below, then use Save current search.'); return rows
        by_id={int(r['id']):r for r in rows}
        key=PREFIX+'selected'
        if st.session_state.get(key) not in by_id and key in st.session_state: del st.session_state[key]
        selected=st.selectbox('Choose a saved search',list(by_id),format_func=lambda i:by_id[i]['name'],key=key)
        record=by_id[selected]
        _summary(record['settings'])
        st.button('Load saved search',key=PREFIX+'load_saved',on_click=_load,args=(record['settings'],profiles,raw))
        st.text_input('New name for rename or duplicate',key=PREFIX+'manage_name',max_chars=100)
        a,b=st.columns(2)
        a.button('Rename',key=PREFIX+'rename',on_click=_rename_or_duplicate,args=(store,selected,False))
        b.button('Duplicate',key=PREFIX+'duplicate',on_click=_rename_or_duplicate,args=(store,selected,True))
        st.checkbox(f"Confirm deletion of {record['name']}",key=PREFIX+f'confirm_delete_{selected}')
        st.button('Delete saved search',key=PREFIX+'delete',on_click=_delete,args=(store,selected))
        return rows


def save_panel(settings,rows):
    """Render before running the search, so zero-result searches can also be saved."""
    if rows is None: return
    store=RecruitmentTemplateStore()
    with st.expander('Save current search',expanded=False):
        st.caption('Stores settings only, never player results. Loading a search reruns it against the current catalogue.')
        st.radio('Season behavior',['fixed','latest'],format_func=lambda p:'Saved search — keep selected season' if p=='fixed' else 'Reusable template — latest available season for this position',key=PREFIX+'save_policy')
        st.text_input('Search name',key=PREFIX+'save_name',max_chars=100)
        st.button('Save as new search',key=PREFIX+'save_new',on_click=_save,args=(store,settings))
        if rows:
            by_id={int(r['id']):r['name'] for r in rows}
            key=PREFIX+'update_id'
            if st.session_state.get(key) not in by_id and key in st.session_state: del st.session_state[key]
            selected=st.selectbox('Replace settings of existing search',list(by_id),format_func=by_id.__getitem__,key=key)
            st.checkbox(f'Confirm replacing settings of {by_id[selected]}',key=PREFIX+f'confirm_update_{selected}')
            st.button('Update selected saved search',key=PREFIX+'update',on_click=_save,args=(store,settings,selected))
