"""Streamlit editor for persistent local recruitment scenarios."""
from html import escape
import pandas as pd
import streamlit as st
from src.scoutiq_shadow_squads import (SquadStore,FORMATIONS,TIERS,PRIORITIES,slots,new_plan,validate_plan,assign,assignment_destinations,reassign,remove,slot_notes,metadata,formation_losses,change_formation,coverage,slot_comparison,queue_recruitment,export_csv)
from src.scoutiq_watchlists import WatchlistStore, entry_key
from src.scoutiq_nine_role_app_support import profile_key, profile_label, league_label
from src.scoutiq_advanced_comparison import request_group_comparison
from src.scoutiq_team_profiles import source_stamp, squad_minutes
from src.scoutiq_team_profiles_ui import _fixtures, _scope, format_season


def pitch_figure(plan,available):
    import plotly.graph_objects as go
    fig=go.Figure()
    fig.add_shape(type='rect',x0=2,x1=98,y0=2,y1=98,line=dict(color='#b7d9c6'),fillcolor='#174f3a',layer='below')
    for y in (2,22,42,62,82):
        fig.add_shape(type='rect',x0=2,x1=98,y0=y,y1=y+10,line_width=0,fillcolor='rgba(255,255,255,.035)',layer='below')
    fig.add_shape(type='line',x0=2,x1=98,y0=50,y1=50,line_color='#b7d9c6',layer='below')
    fig.add_shape(type='circle',x0=38,x1=62,y0=41,y1=59,line_color='#b7d9c6',layer='below')
    for lo,hi in ((2,16),(84,98)):
        fig.add_shape(type='rect',x0=27,x1=73,y0=lo,y1=hi,line_color='#b7d9c6',layer='below')
    for s,l in slots(plan['formation']).items():
        v=plan['slots'][s]; a=v['assignments']; p=a.get('First choice'); b=a.get('Backup'); ok=p and tuple(p['key']) in available
        color='#35d5ad' if ok else '#e8b65b' if p or b or a else '#a0aeb9'
        raw_name=p['name'] if p else 'Vacant'; name=escape(raw_name); short=escape(raw_name if len(raw_name)<=18 else raw_name[:15]+'…')
        detail=f'{escape(s)} · {escape(l["role"])}<br>First choice: {name}<br>Backup: {escape(b["name"]) if b else "Vacant"}<br>Targets: {sum(t in a for t in TIERS[2:])}<br>Priority: {v["priority"]}'
        fig.add_trace(go.Scatter(x=[l['x']],y=[l['y']],mode='markers+text',marker=dict(size=36,color='#12372d',line=dict(color=color,width=2)),text=[escape(s)],textposition='middle center',textfont=dict(color='#fff',size=11),hovertext=[detail],hovertemplate='%{hovertext}<extra></extra>',showlegend=False))
        fig.add_annotation(x=l['x'],y=l['y']-4.4,text=short,showarrow=False,font=dict(size=11,color='#fff'),bgcolor='rgba(10,30,23,.8)')
    fig.update_layout(template='plotly_dark',height=580,margin=dict(l=5,r=5,t=15,b=5),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='#174f3a',xaxis=dict(range=[0,100],visible=False,fixedrange=True),yaxis=dict(range=[0,100],visible=False,fixedrange=True),showlegend=False)
    return fig


def _error(exc):
    if isinstance(exc,ValueError): st.error(str(exc))
    elif type(exc).__name__=='UniqueViolation': st.error('A scenario with that name already exists.')
    else: st.error(f'Squad workspace operation failed ({type(exc).__name__}). Check PostgreSQL, connection settings and permissions.')


def _refresh(message,selected=None):
    st.session_state['_shadow_message']=message
    if selected is not None: st.session_state['_shadow_next']=selected
    st.rerun()


def _save(store,row,plan,name=None):
    try: store.save(row['id'],row['revision'],row['name'] if name is None else name,plan)
    except Exception as exc: _error(exc)
    else: _refresh('Scenario saved.',row['id'])


def _club_candidates(root,role,available,prefix):
    try: stamp=source_stamp(root); fixtures=_fixtures(str(root),stamp)
    except (OSError,ValueError,ImportError,KeyError) as exc:
        st.warning(f'Club source unavailable ({type(exc).__name__}).'); return None
    comps=sorted(fixtures.comp.dropna().astype(str).unique())
    if not comps: return None
    a,b=st.columns(2)
    comp=a.selectbox('Competition',comps,format_func=league_label,key=prefix+'_comp')
    seasons=sorted(fixtures.loc[fixtures.comp.astype(str).eq(comp),'season'].dropna().astype(str).unique(),reverse=True)
    if not seasons: return None
    season=b.selectbox('Season',seasons,format_func=format_season,key=prefix+'_season_'+comp)
    try: frame,apps=_scope(str(root),stamp,comp,season)
    except (OSError,ValueError,ImportError,KeyError,TypeError) as exc:
        st.warning(f'Club squad unavailable ({type(exc).__name__}).'); return None
    names={r.team_id:str(r.team) for r in frame[['team_id','team']].drop_duplicates('team_id').itertuples()}
    if not names: return None
    team=st.selectbox('Club',sorted(names,key=names.__getitem__),format_func=names.__getitem__,key=prefix+'_club_'+comp+'_'+season)
    g=frame.loc[frame.team_id.eq(team)]
    squad=squad_minutes(apps,team,g.match_id)
    choices={}
    for r in squad.itertuples():
        if r.Role!=role: continue
        k=(comp,season,int(r.player_id),role)
        if k in available: choices[k]=f'{r.Player} · {r.Minutes:,.0f} club minutes · {profile_label(available[k])}'
    st.caption('Club minutes come from recorded fixtures. Assigned profiles may include another club in the same competition-season; the saved profile is not a club-only statistical split.')
    if not choices: st.info('No exact available profiles in this recorded position.'); return None
    return st.selectbox('Club squad player',list(choices),format_func=choices.__getitem__,index=None,key=prefix+'_clubplayer_'+comp+'_'+season+'_'+str(team))


def _watchlist_candidates(role,available,prefix):
    try: store=WatchlistStore(); lists=store.lists()
    except Exception as exc: _error(exc); return None
    if not lists: st.info('No saved watchlists.'); return None
    names={r['id']:r['name'] for r in lists}
    lid=st.selectbox('Watchlist',list(names),format_func=names.__getitem__,key=prefix+'_wl')
    try: entries=store.entries(lid)
    except Exception as exc: _error(exc); return None
    choices={}
    for e in entries:
        k=entry_key(e)
        if k[3]==role and k in available: choices[k]=profile_label(available[k])
    if not choices: st.info('No available saved profiles for this recorded position.'); return None
    return st.selectbox('Watchlist player',list(choices),format_func=choices.__getitem__,index=None,key=prefix+'_wlplayer_'+str(lid))


def shadow_page(profiles,root,picker,open_profile,save_profile_button):
    st.title('Shadow squads & recruitment planning')
    st.caption('Local planning workspace. Build alternative squads from exact recorded profiles; this is not a current registered roster or a transfer feasibility model.')
    store=SquadStore()
    if '_shadow_message' in st.session_state: st.success(st.session_state.pop('_shadow_message'))
    with st.expander('Database setup'):
        st.caption('Uses the same local PostgreSQL connection as Watchlists. Initializes a separate scenario table; existing data is preserved.')
        if st.button('Initialize shadow squad table',key='shadow_init'):
            try: store.initialize()
            except Exception as exc: _error(exc)
            else: _refresh('Shadow squad table is ready.')
    try: rows=store.lists()
    except Exception as exc: _error(exc); st.info('Initialize the shadow squad table before first use.'); return
    with st.form('shadow_create'):
        a,b=st.columns(2); name=a.text_input('New scenario name',max_chars=100); formation=b.selectbox('Starting formation',list(FORMATIONS))
        if st.form_submit_button('Create squad scenario'):
            try: new=store.create(name,new_plan(formation))
            except Exception as exc: _error(exc)
            else: _refresh('Scenario created.',new['id'])
    if not rows: st.info('Create your first scenario.'); return
    names={r['id']:r['name'] for r in rows}; pending=st.session_state.pop('_shadow_next',None)
    if pending in names: st.session_state['shadow_active']=pending
    elif st.session_state.get('shadow_active') not in names: st.session_state['shadow_active']=next(iter(names))
    selected=st.selectbox('Active scenario',list(names),format_func=names.__getitem__,key='shadow_active')
    try: row=store.get(selected); plan=validate_plan(row['plan']) if row else None
    except Exception as exc: _error(exc); return
    if plan is None: st.warning('Scenario is no longer available.'); return
    scope=f'shadow_{selected}_{row["revision"]}'
    available={profile_key(r):r for _,r in profiles.iterrows()}
    with st.expander('Scenario settings'):
        with st.form(scope+'_meta'):
            title=st.text_input('Scenario name',value=row['name'],max_chars=100)
            club=st.text_input('Club / project context (optional)',value=plan['club_context'],max_chars=300)
            notes=st.text_area('Overall recruitment strategy',value=plan['notes'],max_chars=10000)
            if st.form_submit_button('Save scenario settings'):
                try: updated=metadata(plan,notes,club)
                except ValueError as exc: _error(exc)
                else: _save(store,row,updated,title)
        chosen=st.selectbox('Change formation',list(FORMATIONS),index=list(FORMATIONS).index(plan['formation']),key=scope+'_formation')
        losses=formation_losses(plan,chosen)
        confirm=False
        if losses:
            st.warning('Changing formation removes assignments or requirements from: '+', '.join(losses)+'. Duplicate the scenario first to preserve these.')
            confirm=st.checkbox('Confirm removal of these slots',key=scope+'_loss')
        if st.button('Apply formation',disabled=chosen==plan['formation'] or (bool(losses) and not confirm),key=scope+'_formation_apply'):
            _save(store,row,change_formation(plan,chosen,confirm_loss=confirm))
        with st.form(scope+'_duplicate'):
            duplicate=st.text_input('New name for copied scenario',max_chars=100)
            if st.form_submit_button('Duplicate scenario'):
                try: new=store.create(duplicate,plan)
                except Exception as exc: _error(exc)
                else: _refresh('Scenario duplicated.',new['id'])
        confirm_delete=st.checkbox('Confirm deletion of this scenario',key=scope+'_delete_confirm')
        if st.button('Delete scenario',disabled=not confirm_delete,key=scope+'_delete'):
            try: store.delete(selected,row['revision'])
            except Exception as exc: _error(exc)
            else: _refresh('Scenario deleted.')
    cov=coverage(plan,available)
    a,b,c,d=st.columns(4); a.metric('First choices',f'{sum(x["First choice available"] for x in cov)}/11'); b.metric('Backups',f'{sum(x["Backup available"] for x in cov)}/11'); c.metric('Saved targets',sum(x['Targets'] for x in cov)); d.metric('High-priority slots',sum(x['Priority']=='High' for x in cov))
    if any(x['Unavailable profiles'] for x in cov): st.warning('Some saved historical profiles are unavailable. Their snapshots are retained; they do not count as available depth.')
    st.plotly_chart(pitch_figure(plan,available),width='stretch',key=scope+'_pitch',config={'displaylogo':False,'toImageButtonOptions':{'filename':'shadow_squad','format':'png','scale':2}})
    st.caption('Green: available first choice. Amber: assignments exist without an available first choice. Grey: empty. Side-specific slots represent tactical locations, not verified left/right-foot or side eligibility.')
    st.subheader('Squad depth & recruitment gaps')
    st.dataframe(pd.DataFrame(cov),hide_index=True,width='stretch')
    layout=slots(plan['formation']); slot=st.selectbox('Edit formation slot',list(layout),format_func=lambda s:f'{s} · {layout[s]["role"]}',key='shadow_slot_'+str(selected)+'_'+plan['formation'])
    role=layout[slot]['role']; v=plan['slots'][slot]; prefix=scope+'_'+slot
    with st.form(prefix+'_notes'):
        priority=st.selectbox('Recruitment priority',PRIORITIES,index=PRIORITIES.index(v['priority']))
        req=st.text_area('Role requirements and scouting notes',value=v['requirements'],max_chars=3000,placeholder='E.g. progressive passing, defensive coverage, age range…')
        if st.form_submit_button('Save positional requirements'):
            _save(store,row,slot_notes(plan,slot,priority,req))
    st.button('Open recruitment search for this role',on_click=queue_recruitment,args=(st.session_state,role),key=prefix+'_search',disabled=not any(k[3]==role for k in available))
    st.caption('Role is preselected; apply your written requirements using the existing recruitment filters. Notes do not automatically become statistical filters.')
    keys=slot_comparison(plan,slot,available)
    st.button('Compare assigned profiles',on_click=request_group_comparison,args=(st.session_state,keys),disabled=len(keys)<2,key=prefix+'_compare')
    for t in TIERS:
        p=v['assignments'].get(t)
        if not p: continue
        k=tuple(p['key']); a,b,c=st.columns([4,2,1]); a.write(f'**{t}:** {p["name"]} · {p["club"]} · {k[1]}')
        if k in available:
            b.button('Open profile',on_click=open_profile,args=(k,),key=prefix+'_open_'+t)
        else: b.caption('Unavailable')
        if c.button('Remove',key=prefix+'_remove_'+t): _save(store,row,remove(plan,slot,t))
    # Work on the selected slot's saved assignments, including unavailable historical
    # profiles. No re-selection or changes to exact profile identity are necessary.
    with st.expander('Edit existing player assignment',expanded=False):
        assigned=[t for t in TIERS if t in v['assignments']]
        if not assigned:
            st.info('No assigned players in this formation slot yet.')
        else:
            source_tier=st.selectbox('Player to move or promote',assigned,
                format_func=lambda t:f'{t} — {v["assignments"][t]["name"]}',key=prefix+'_edit_source')
            destinations=assignment_destinations(plan,slot,source_tier)
            def destination_label(dest):
                occupant=destinations[dest]
                return f'{dest[0]} · {dest[1]} — '+(f'Swap with {occupant["name"]}' if occupant else 'Empty')
            dest=st.selectbox('New slot and assignment type',list(destinations),
                format_func=destination_label,index=None,placeholder='Choose a destination',
                key=prefix+'_edit_destination_'+source_tier)
            if dest is not None:
                player=v['assignments'][source_tier]['name']; other=destinations[dest]
                st.write(f'{player}: {slot} / {source_tier} → {dest[0]} / {dest[1]}')
                confirmed=True
                if other is not None:
                    st.write(f'{other["name"]}: {dest[0]} / {dest[1]} → {slot} / {source_tier}')
                    confirmed=st.checkbox('Confirm swap — keep both players',
                        key=prefix+'_edit_confirm_'+source_tier+'_'+dest[0]+'_'+dest[1])
                if st.button('Swap player assignments' if other else 'Move player assignment',
                             disabled=not confirmed,key=prefix+'_edit_apply_'+source_tier):
                    try: updated=reassign(plan,slot,source_tier,*dest,confirm_swap=confirmed)
                    except ValueError as exc: _error(exc)
                    else: _save(store,row,updated)
            st.caption('Only slots with the same recorded role are offered. Position requirements and priorities stay with their slots. A swap preserves both saved player profiles.')
    st.subheader('Assign a player')
    tier=st.selectbox('Assignment type',TIERS,key=prefix+'_tier')
    source=st.radio('Player source',['Player catalogue','Watchlist','Recorded club squad'],horizontal=True,key=prefix+'_source')
    if source=='Watchlist': k=_watchlist_candidates(role,available,prefix)
    elif source=='Recorded club squad': k=_club_candidates(root,role,available,prefix)
    else: k=picker(profiles,prefix+'_catalogue','Select exact profile',role,min_minutes=1)
    if k is not None and k in available:
        r=available[k]; st.write(profile_label(r))
        existing=v['assignments'].get(tier)
        confirmed=True
        if existing is not None:
            st.warning(f'Replacing {existing["name"]} will remove that assignment. To keep both players, use Edit existing player assignment instead.')
            confirmed=st.checkbox('Confirm replacement of existing player',key=prefix+'_replace_'+tier+'_'+repr(k))
        if st.button('Replace player assignment' if existing else 'Save player assignment',disabled=not confirmed,key=prefix+'_assign'):
            try: updated=assign(plan,slot,tier,k,str(r.player),str(r.profile_last_team),int(r.minutes))
            except ValueError as exc: _error(exc)
            else: _save(store,row,updated)
        save_profile_button(r,prefix+'_watchlist_save')
    st.download_button('Download squad plan (CSV)',export_csv(row['name'],plan),file_name='scoutiq_shadow_squad.csv',mime='text/csv',key=scope+'_export')
    st.caption('Local research only. Source rights unresolved; do not publish generated data.')
