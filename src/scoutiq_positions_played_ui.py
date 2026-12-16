"""Positions played panel; shares the existing verified appearance loader/cache."""
import streamlit as st
from src.scoutiq_match_ui import cached_player_matches
from src.scoutiq_match_analysis import source_stamp, reconcile_usage
from src.scoutiq_positions_played import season_options,season_label,position_summary,position_figure,UNKNOWN


def positions_played_panel(row,root,usage_loader):
    st.subheader('Positions played')
    pid=row['player_id']
    key=f'positions_played_{pid}'
    try:
        matches=cached_player_matches(str(root),pid,source_stamp(root))
        reconcile_usage(matches,usage_loader(),pid)
        seasons=season_options(matches)
    except (OSError,ValueError,ImportError,KeyError,TypeError) as exc:
        st.warning(f'Position history is unavailable: {exc}'); return
    if not seasons:
        st.info('No recorded appearances.'); return
    a,b=st.columns([3,2])
    period=a.selectbox('Period',[*seasons,'career'],format_func=lambda v: season_label(None if v=='career' else v),key=key+'_period',index=0)
    season=None if period=='career' else period
    size_by=b.radio('Circle size',['Minutes','Appearances'],horizontal=True,key=key+'_size')
    try:
        table=position_summary(matches,season)
    except (ValueError,KeyError,TypeError) as exc:
        st.warning(f'Unable to summarize positions: {exc}'); return
    if table.empty:
        st.info('No recorded appearances in this period.'); return
    a,b=st.columns([1,1.15])
    with a:
        st.plotly_chart(position_figure(table,size_by),width='stretch',key=key+'_pitch',config={'displayModeBar':False})
    with b:
        st.caption('Recorded league appearances · all covered clubs and competitions')
        c,d=st.columns(2)
        c.metric('Appearances',f'{table.Appearances.sum():,}'); d.metric('Minutes',f'{table.Minutes.sum():,}')
        st.dataframe(table.drop(columns='Code').round({'Share (%)':1}),hide_index=True,width='stretch',
                     column_config={'Share (%)':st.column_config.NumberColumn('Minutes share (%)',format='%.1f')})
        unknown=table.loc[table.Code.eq(UNKNOWN)]
        if len(unknown):
            st.caption(f"Position not recorded: {int(unknown.Minutes.sum()):,} minutes. Included in totals, not placed on pitch.")
    st.caption('Larger circles show greater usage. Positions are lineup roles, not touch locations or exact in-match movements.')
    with st.expander('How to read the positions'):
        st.caption('Defaults to the player’s latest available recorded season, not the current real-world season. All-career includes only the covered leagues and seasons. Counts, goals and assists use the full positive-minute appearance assigned to its recorded position; position changes within a match cannot be recovered. LWB/RWB represent the provider’s left/right wide defensive roles. Circle area follows minutes or appearances with a minimum size for readability. Unavailable goals or assists are blank, not zero.')
