"""Expandable task-based sidebar; all canonical ScoutIQ routes stay unchanged."""
GROUPS={
    'Home': {'Overview':'Overview'},
    'Players': {'Player explorer':'Find a player','Player profile':'Player profile','Player comparison':'Compare players'},
    'Recruitment': {'Natural-language recruitment':'Describe your target','Recruitment search':'Search by statistics','Similar players':'Find similar players'},
    'Teams': {'Team statistical profiles':'Club profiles'},
    'Analysis': {'Visual analysis':'Compare statistics','PCA player maps':'Playing-style map'},
    'My scouting': {'Watchlists':'Watchlists','Shadow squads':'Shadow squads'},
}
PAGE_GROUP={p:g for g,pages in GROUPS.items() for p in pages}
GROUP_KEY='_scoutiq_sidebar_group'
VIEW_KEY='_scoutiq_sidebar_view'
EXPANDED_KEY='_scoutiq_sidebar_expanded'
LAST_PAGE_KEY='_scoutiq_sidebar_last_page'


def sync_navigation(state):
    """Consume existing queued links and expand the destination when appropriate."""
    from src.scoutiq_nine_role_navigation import apply_requested_navigation, REQUEST_KEY
    requested=state.get(REQUEST_KEY)
    apply_requested_navigation(state)
    page=state.get('nav','Overview')
    if page not in PAGE_GROUP: page='Overview'
    group=PAGE_GROUP[page]
    if requested is not None or state.get(LAST_PAGE_KEY)!=page or EXPANDED_KEY not in state:
        state[EXPANDED_KEY]=group if len(GROUPS[group])>1 else None
    elif state[EXPANDED_KEY] not in (None,group):
        state[EXPANDED_KEY]=group if len(GROUPS[group])>1 else None
    state['nav']=page
    state[GROUP_KEY]=group
    state[VIEW_KEY]=page
    state[LAST_PAGE_KEY]=page
    return page


def open_page(state,page):
    if page not in PAGE_GROUP: raise ValueError('Unknown page')
    group=PAGE_GROUP[page]
    state['nav']=page
    state[GROUP_KEY]=group
    state[VIEW_KEY]=page
    state[LAST_PAGE_KEY]=page
    state[EXPANDED_KEY]=group if len(GROUPS[group])>1 else None


def toggle_group(state,group):
    if group not in GROUPS: raise ValueError('Unknown section')
    pages=GROUPS[group]
    if len(pages)>1 and state.get('nav') in pages:
        state[EXPANDED_KEY]=None if state.get(EXPANDED_KEY)==group else group
    else:
        open_page(state,next(iter(pages)))


# Backwards-compatible pure helpers for previous tests/callers.
def group_changed(state):
    g=state[GROUP_KEY]
    old=state.get('nav')
    open_page(state,old if old in GROUPS[g] else next(iter(GROUPS[g])))


def view_changed(state):
    p=state[VIEW_KEY]
    if p in GROUPS[state[GROUP_KEY]]: open_page(state,p)


def sidebar_navigation():
    import streamlit as st
    page=sync_navigation(st.session_state)
    active=PAGE_GROUP[page]
    expanded=st.session_state[EXPANDED_KEY]
    # Buttons have independent widget keys. No widget owns the canonical route,
    # so callbacks and existing queued navigation can safely change it.
    for i,(group,pages) in enumerate(GROUPS.items()):
        arrow=('▾ ' if expanded==group else '▸ ') if len(pages)>1 else ''
        st.sidebar.button(arrow+group,key=f'_scoutiq_nav_group_{i}',
                          width='stretch',type='primary' if active==group else 'secondary',
                          on_click=toggle_group,args=(st.session_state,group))
        if expanded==group and len(pages)>1:
            for j,(route,label) in enumerate(pages.items()):
                # Indent the child labels beneath their parent, rather than
                # adding a separate Choose view widget elsewhere in the sidebar.
                st.sidebar.button(('↳ ✓ ' if route==page else '↳ ')+label,
                                  key=f'_scoutiq_nav_child_{i}_{j}',width='stretch',
                                  type='secondary',on_click=open_page,args=(st.session_state,route))
    return page
