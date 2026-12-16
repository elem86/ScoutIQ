"""Five task-oriented entry points using existing widget-safe navigation."""
from src.scoutiq_nine_role_navigation import REQUEST_KEY

ACTIONS={
 'Look up a player':('Player explorer','Explore player performance, positions and career history.'),
 'Find recruitment targets':('Recruitment search','Search for players by footballing requirements and preferences.'),
 'Find similar players':('Similar players','Find players with a similar playing style.'),
 'Compare players':('Player comparison','Evaluate candidates alongside one another.'),
 'Review my watchlists':('Watchlists','Manage and review recruitment shortlists.'),
}

def queue_action(state, action):
    if action not in ACTIONS: raise ValueError('Unknown overview action')
    state[REQUEST_KEY]=ACTIONS[action][0]


def overview_launcher():
    import streamlit as st
    with st.container(border=True):
        st.subheader('What would you like to do?')
        action=st.selectbox('Choose an action',list(ACTIONS),index=None,placeholder='Select a task…',key='overview_quick_action')
        if action is not None:
            page, description=ACTIONS[action]
            st.caption(description)
            st.button('Continue to '+page,on_click=queue_action,args=(st.session_state,action),key='overview_continue',type='primary')
        else:
            st.caption('Choose a task or use the sidebar to explore ScoutIQ.')
