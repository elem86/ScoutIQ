import ast
import sys
import types
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd
from src.scoutiq_positions_played import position_summary, position_figure, season_options, season_label, POSITIONS, UNKNOWN
from src.scoutiq_navigation_ui import GROUPS, PAGE_GROUP, GROUP_KEY, VIEW_KEY, sync_navigation, group_changed, view_changed, sidebar_navigation, EXPANDED_KEY, toggle_group, open_page
from install_ui_consolidation import edit_main, plan, COPY, SIGNED


def sample():
    return pd.DataFrame({'match_id':[1,2,3,4,5,6,7,8], 'player_id':[10]*8,
        'season':['2526','2526','2526','2425','2425','2425','2526','2526'],
        'position':['DL','DR','Sub','ML','AML','DL','FW',None],
        'minutes':[90,60,15,90,45,90,0,30], 'goals':[1,0,0,2,1,0,1,0], 'assists':[0,1,0,0,1,2,0,0]})

# Exact integration anchors are taken from the inspected develop entry point.
FIXTURE='''from src.scoutiq_match_ui import match_profile_panel
from src.scoutiq_recruitment_assistant_ui import assistant_page
from src.scoutiq_pca_maps_ui import pca_page
from src.scoutiq_team_profiles_ui import team_page
from src.scoutiq_shadow_squads_ui import shadow_page

def show_recorded_position_usage(row):
    st.write(row)


def full_profile(engine, profiles):
    q=profiles.iloc[0]
    ml_ready=True
    key=1
    raw=None
    show_recorded_position_usage(q)
    historical_profile_panel(q, raw, profiles, lambda: load_position_usage(str(ROOT)), open_profile)
    match_profile_panel(q, ROOT, lambda: load_position_usage(str(ROOT)))
    # Editorial scouting view: original
    scouting, n_scout = descriptive_percentiles(q, raw)
    if scouting.empty:
        st.info('No data')
    assessment=written_report_panel(ROOT,q)
    extended_profile_panel(q, raw, profiles)
    profile_report_panel(engine,q,raw,scouting,ml_ready,lambda: load_position_usage(str(ROOT)),assessment=assessment)
    similar_players_preview(engine, q, raw, ml_ready)
    if ml_ready:
        with st.expander(f'Advanced · Similarity-model feature radar · {q.primary_position}'):
            st.write(q)
    else:
        st.info('No model')
    st.subheader('Observed career history')
    history=profiles
    if key:
        st.button('Open history')


def main():
    apply_requested_navigation(st.session_state)
    page = st.sidebar.radio('Navigation', ['Overview','Player explorer','Player profile','Similar players','Player comparison','Recruitment search','Natural-language recruitment','Visual analysis', 'PCA player maps', 'Team statistical profiles', 'Shadow squads', 'Watchlists'], key='nav')
    st.caption(NOTICE)
    if page == 'Natural-language recruitment':
        assistant_page(profiles, raw, open_profile, save_profile_button)
'''

class PositionTests(unittest.TestCase):
    def test_latest(self):
        self.assertEqual(season_options(sample()),['2526','2425'])
        self.assertEqual(season_label('2526'),'2025/26')
        self.assertEqual(season_label(None),'All recorded career')
    def test_latest_season_and_unknown(self):
        t=position_summary(sample(),'2526').set_index('Code')
        self.assertEqual(set(t.index),{'DL','DR',UNKNOWN})
        self.assertEqual(t.loc['DL','Minutes'],90)
        self.assertEqual(t.loc[UNKNOWN,'Minutes'],45)
        self.assertEqual(t.loc[UNKNOWN,'Appearances'],2)
        self.assertAlmostEqual(t['Share (%)'].sum(),100)
        self.assertEqual(t.Appearances.sum(),4)
    def test_career_and_counts(self):
        t=position_summary(sample()).set_index('Code')
        self.assertEqual(t.Minutes.sum(),420)
        self.assertEqual(t.Appearances.sum(),7)
        self.assertEqual(t.loc['DL','Minutes'],180)
        self.assertEqual(t.loc['DL','Assists'],2)
        self.assertEqual(t.loc['ML','Goals'],2)
        self.assertNotIn('FW',t.index)
    def test_historical(self):
        t=position_summary(sample(),'2425')
        self.assertEqual(t.Minutes.sum(),225)
        self.assertEqual(t.Appearances.sum(),3)
    def test_missing_counts_not_zero(self):
        f=sample(); f.loc[5,'assists']=float('nan')
        t=position_summary(f).set_index('Code')
        self.assertTrue(pd.isna(t.loc['DL','Assists']))
        self.assertEqual(t.loc['DR','Assists'],1)
        self.assertTrue(position_summary(f.drop(columns='goals')).Goals.isna().all())
    def test_bad_rows(self):
        f=sample(); f.loc[1,'match_id']=1
        with self.assertRaises(ValueError): position_summary(f)
        f=sample(); f.loc[1,'player_id']=11
        with self.assertRaises(ValueError): position_summary(f)
        f=sample(); f.loc[1,'minutes']=-1
        with self.assertRaises(ValueError): position_summary(f)
    def test_unknown_unmapped_off_pitch(self):
        f=sample(); f['position']='Sub'
        t=position_summary(f); self.assertEqual(t.Code.tolist(),[UNKNOWN])
        self.assertEqual(len(position_figure(t).data),0)
    def test_pitch_geometry_and_sizes(self):
        t=position_summary(sample())
        fig=position_figure(t); trace=fig.data[0]
        self.assertEqual(len(trace.x),len(t)-1)
        self.assertIn('LB',trace.text); self.assertIn('RB',trace.text)
        self.assertLess(POSITIONS['DL'][2],POSITIONS['DR'][2])
        self.assertGreater(POSITIONS['FW'][3],POSITIONS['GK'][3])
        sizes=dict(zip(trace.text,trace.marker.size))
        self.assertGreater(sizes['LB'],sizes['RB'])
        self.assertEqual(len(position_figure(t,'Appearances').data),1)
        self.assertEqual(fig.layout.yaxis.scaleanchor,'x')
        fig.to_json()
    def test_all_source_codes(self):
        f=sample().iloc[:1]; rows=[]
        for i,code in enumerate(POSITIONS):
            r=f.copy();r['match_id']=i;r['position']=code;rows.append(r)
        t=position_summary(pd.concat(rows)); fig=position_figure(t)
        self.assertEqual(set(t.Code),set(POSITIONS))
        self.assertEqual(len(fig.data[0].text),16)
    def test_empty(self):
        self.assertTrue(position_summary(sample(),'2324').empty)
        self.assertTrue(position_summary(sample().iloc[:0]).empty)

class NavigationTests(unittest.TestCase):
    def setUp(self):
        # Use the actual navigation module when installed in ScoutIQ. For the
        # standalone ZIP test, mimic the inspected, unchanged queue contract.
        try: import src.scoutiq_nine_role_navigation
        except ModuleNotFoundError:
            m=types.ModuleType('src.scoutiq_nine_role_navigation')
            def apply(state):
                requested=state.pop('_scoutiq_requested_navigation',None)
                if requested is not None: state['nav']=requested
            m.apply_requested_navigation=apply
            m.REQUEST_KEY="_scoutiq_requested_navigation"
            self.addCleanup(patch.stopall)
            patch.dict(sys.modules,{'src.scoutiq_nine_role_navigation':m}).start()
    def test_all_routes(self):
        self.assertEqual(len(GROUPS),6); self.assertEqual(len(PAGE_GROUP),12)
        for page in PAGE_GROUP:
            s={'_scoutiq_requested_navigation':page}
            self.assertEqual(sync_navigation(s),page)
            self.assertEqual(s[GROUP_KEY],PAGE_GROUP[page]);self.assertEqual(s[VIEW_KEY],page)
            self.assertNotIn('_scoutiq_requested_navigation',s)
    def test_group_switch(self):
        s={'nav':'Player profile',GROUP_KEY:'Recruitment'};group_changed(s)
        self.assertEqual(sync_navigation(s),'Natural-language recruitment')
        s[VIEW_KEY]='Similar players';view_changed(s)
        self.assertEqual(sync_navigation(s),'Similar players')
    def test_legacy_session_and_invalid(self):
        self.assertEqual(sync_navigation({'nav':'Watchlists'}),'Watchlists')
        self.assertEqual(sync_navigation({'nav':'removed'}),'Overview')
    def test_profile_and_watchlist_requests_override_group(self):
        s={'nav':'Team statistical profiles','opened_profile':('ita','2526',10,'Centre-back'),'_scoutiq_requested_navigation':'Player profile'}
        self.assertEqual(sync_navigation(s),'Player profile'); self.assertEqual(s['opened_profile'][2],10)
        s['_scoutiq_requested_navigation']='Watchlists'; self.assertEqual(sync_navigation(s),'Watchlists')
    def test_sidebar_render(self):
        class Sidebar:
            def __init__(self): self.buttons=[]
            def button(self,label,**kwargs): self.buttons.append((label,kwargs))
        state={'nav':'PCA player maps'}; sidebar=Sidebar()
        st=types.SimpleNamespace(session_state=state,sidebar=sidebar)
        with patch.dict(sys.modules,{'streamlit':st}):
            self.assertEqual(sidebar_navigation(),'PCA player maps')
        labels=[label for label,_ in sidebar.buttons]
        self.assertEqual(labels,['Home','▸ Players','▸ Recruitment','Teams','▾ Analysis','↳ Compare statistics','↳ ✓ Playing-style map','▸ My scouting'])
        # Click the actual registered callbacks, then render another run.
        click=sidebar.buttons[2][1]; click['on_click'](*click['args'])
        sidebar.buttons.clear()
        with patch.dict(sys.modules,{'streamlit':st}):
            self.assertEqual(sidebar_navigation(),'Natural-language recruitment')
        labels=[label for label,_ in sidebar.buttons]
        self.assertEqual(labels[2:6],['▾ Recruitment','↳ ✓ Describe your target','↳ Search by statistics','↳ Find similar players'])
        click=sidebar.buttons[5][1]; click['on_click'](*click['args'])
        self.assertEqual(sync_navigation(state),'Similar players')
        self.assertEqual(state[EXPANDED_KEY],'Recruitment')
        self.assertEqual(len({kwargs['key'] for _,kwargs in sidebar.buttons}),len(sidebar.buttons))
    def test_collapse_and_reopen(self):
        state={'nav':'Recruitment search'}; sync_navigation(state)
        toggle_group(state,'Recruitment'); self.assertIsNone(state[EXPANDED_KEY])
        self.assertEqual(sync_navigation(state),'Recruitment search'); self.assertIsNone(state[EXPANDED_KEY])
        toggle_group(state,'Recruitment'); self.assertEqual(sync_navigation(state),'Recruitment search')
        self.assertEqual(state[EXPANDED_KEY],'Recruitment')
    def test_queued_navigation_reopens_collapsed_group(self):
        state={'nav':'Player profile'}; sync_navigation(state); toggle_group(state,'Players')
        self.assertIsNone(state[EXPANDED_KEY]); state['_scoutiq_requested_navigation']='Player profile'
        self.assertEqual(sync_navigation(state),'Player profile'); self.assertEqual(state[EXPANDED_KEY],'Players')
    def test_single_page_sections(self):
        state={'nav':'Shadow squads'}; sync_navigation(state)
        toggle_group(state,'Teams'); self.assertEqual(sync_navigation(state),'Team statistical profiles'); self.assertIsNone(state[EXPANDED_KEY])
        toggle_group(state,'Home'); self.assertEqual(sync_navigation(state),'Overview'); self.assertIsNone(state[EXPANDED_KEY])
    def test_every_child_route(self):
        state={}
        for route,group in PAGE_GROUP.items():
            open_page(state,route)
            self.assertEqual(sync_navigation(state),route)
            self.assertEqual(state[EXPANDED_KEY],group if len(GROUPS[group])>1 else None)

class PanelTests(unittest.TestCase):
    def test_panel_latest_and_career(self):
        import importlib.util
        from unittest.mock import Mock
        class UI:
            def __init__(self,career=False): self.career=career; self.tables=[]; self.figures=[]; self.warnings=[]; self.column_config=types.SimpleNamespace(NumberColumn=lambda *a,**k:None)
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def columns(self,n): return [self]*(len(n) if isinstance(n,list) else n)
            def selectbox(self,label,options,format_func,key,index):
                self.labels=[format_func(v) for v in options]
                return options[-1] if self.career else options[index]
            def radio(self,label,options,**kwargs): return options[0]
            def dataframe(self,table,**kwargs): self.tables.append(table)
            def plotly_chart(self,fig,**kwargs): self.figures.append(fig)
            def warning(self,msg): self.warnings.append(msg)
            def subheader(self,*args): pass
            def caption(self,*args): pass
            def metric(self,*args): pass
            def info(self,*args): pass
            def expander(self,*args): return self
        for career,total in [(False,195),(True,420)]:
            st=UI(career)
            loader=Mock(return_value=sample().loc[sample().minutes.gt(0)])
            reconcile=Mock()
            fake_match=types.ModuleType('src.scoutiq_match_ui'); fake_match.cached_player_matches=loader
            fake_analysis=types.ModuleType('src.scoutiq_match_analysis'); fake_analysis.source_stamp=lambda root:('stamp',); fake_analysis.reconcile_usage=reconcile
            file=Path(__file__).resolve().parents[1]/'src'/'scoutiq_positions_played_ui.py'
            with patch.dict(sys.modules,{'streamlit':st,'src.scoutiq_match_ui':fake_match,'src.scoutiq_match_analysis':fake_analysis}):
                spec=importlib.util.spec_from_file_location('_positions_panel_test',file); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                mod.positions_played_panel({'player_id':10},'.',lambda:None)
                self.assertFalse(st.warnings)
                self.assertEqual(st.labels,['2025/26','2024/25','All recorded career'])
                self.assertEqual(st.tables[0].Minutes.sum(),total)
                self.assertEqual(len(st.figures),1)
                reconcile.assert_called_once()

class InstallerTests(unittest.TestCase):
    def test_profile_calls_preserved_and_reordered(self):
        after=edit_main(FIXTURE);ast.parse(after)
        self.assertIn('page = sidebar_navigation()',after)
        self.assertIn('positions_played_panel(row, ROOT',after)
        for name in ('historical_profile_panel','match_profile_panel','written_report_panel','profile_report_panel','similar_players_preview','extended_profile_panel'):
            self.assertEqual(after.count(name+'('),FIXTURE.count(name+'('))
        self.assertLess(after.index('extended_profile_panel(q'),after.index('historical_profile_panel(q'))
        self.assertLess(after.index('scouting, n_scout'),after.index('profile_report_panel(engine'))
        self.assertEqual(after,edit_main(after))
    def test_fail_closed(self):
        with self.assertRaises(ValueError):edit_main(FIXTURE.replace('    assessment=written_report_panel(ROOT,q)\n',''))
        with self.assertRaises(ValueError):edit_main(FIXTURE+'\nimport src.scoutiq_spatial\n')
    def test_no_signed_changes_and_dry_plan(self):
        self.assertFalse(SIGNED.intersection(COPY))
        for encoding, newline in [('utf-8','\n'), ('utf-8','\r\n'), ('utf-8-sig','\r\n')]:
            with self.subTest(encoding=encoding, newline=repr(newline)), TemporaryDirectory() as tmp:
                root=Path(tmp)
                for name in COPY:
                    p=root/name
                    p.parent.mkdir(parents=True,exist_ok=True)
                    content=FIXTURE if name=='streamlit_app_v4.py' else '# placeholder\n'
                    p.write_bytes(content.replace('\n',newline).encode(encoding))
                # Compare original bytes, not locale-decoded text. Dry runs
                # must preserve even CRLF line endings and UTF-8 BOMs.
                before = {name: (root/name).read_bytes() for name in COPY}
                changed,_=plan(root)
                self.assertIn('streamlit_app_v4.py',changed)
                for name, original in before.items():
                    self.assertEqual((root/name).read_bytes(), original, name)
                self.assertFalse(SIGNED.intersection(changed))

    def test_copy_and_mode_preservation_on_installed_app(self):
        # Representative exact lines from the inspected current recruitment UI.
        assistant = """def page(st,a,b,c):
    routine=['Default minimum is 900']; important=['Check this warning']
    if important: st.warning(' '.join(important))
    if routine: st.caption(' '.join(routine))
    st.subheader('Review interpreted search')
    if st.button('Approve criteria and search players',type='primary'):
        run_plan()
"""
        criteria = """def page(st):
    mode=st.radio('Search mode',['Statistical leaderboard','Custom recruitment criteria','Weighted recruitment fit'],horizontal=True,key='criteria_mode')
    weighted=mode=='Weighted recruitment fit'
    fit=False if weighted else st.radio('Rank matching players by',['Mean directional percentile','Selected statistic'],horizontal=True,key='criteria_order')=='Mean directional percentile'
    return mode,weighted,fit
"""
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in COPY:
                path=root/name; path.parent.mkdir(parents=True,exist_ok=True)
                content=edit_main(FIXTURE) if name=='streamlit_app_v4.py' else assistant if name.endswith('recruitment_assistant_ui.py') else criteria if name.endswith('scoutiq_criteria_ui.py') else '# other UI\n'
                path.write_text(content,encoding='utf-8')
            for name in SIGNED:
                path=root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b'# signed source\r\n')
            changed,_=plan(root)
            a=changed['src/scoutiq_recruitment_assistant_ui.py']; c=changed['src/scoutiq_criteria_ui.py']
            self.assertIn('Search assumptions & defaults',a)
            self.assertIn("if important: st.warning(' '.join(important))",a)
            self.assertIn('Find matching players',a); self.assertIn('run_plan()',a)
            self.assertIn('Top performers',c); self.assertIn('Overall match to requirements',c)
            self.assertIn("weighted=mode=='Weighted recruitment fit'",c)
            self.assertIn("=='Mean directional percentile'",c)
            # Exercise the actual formatted radio values and mode decisions.
            class Fake:
                def radio(self,label,options,format_func,**kwargs):
                    self.labels=[format_func(v) for v in options]
                    self.assertions=options
                    return options[-1]
            ns={}; exec(compile(c,'criteria','exec'),ns)
            self.assertEqual(ns['page'](Fake()),('Weighted recruitment fit',True,False))
            for name,content in changed.items(): (root/name).write_text(content,encoding='utf-8')
            self.assertEqual(plan(root)[0],{})
            for name in SIGNED: self.assertEqual((root/name).read_bytes(),b'# signed source\r\n')

if __name__=='__main__': unittest.main()
