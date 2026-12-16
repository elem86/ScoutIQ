"""Regression tests for the sidebar nav crash and stale position radar."""
import ast
import unittest
from pathlib import Path

from src.scoutiq_nine_role_navigation import (
    PROFILE_PAGE, REQUEST_KEY, selector_key_for_profile,
    request_profile, role_selected, apply_requested_navigation,
)


class ProfileNavigationTests(unittest.TestCase):
    def setUp(self):
        self.cm = ('ita', '2526', 123, 'Central midfielder')
        self.dm = ('ita', '2526', 123, 'Defensive midfielder')

    def test_sidebar_key_unchanged_until_next_render(self):
        state={'nav': 'Player explorer'}
        request_profile(state,self.cm)
        self.assertEqual(state['nav'], 'Player explorer')
        self.assertEqual(state['opened_profile'],self.cm)
        self.assertEqual(state[selector_key_for_profile(self.cm)],self.cm)
        self.assertEqual(state[REQUEST_KEY],PROFILE_PAGE)
        apply_requested_navigation(state)
        self.assertEqual(state['nav'],PROFILE_PAGE)
        self.assertNotIn(REQUEST_KEY,state)

    def test_role_change_updates_profile_before_render(self):
        state={'nav':PROFILE_PAGE}
        request_profile(state,self.cm)
        apply_requested_navigation(state)
        selector_key=selector_key_for_profile(self.cm)
        self.assertEqual(selector_key,selector_key_for_profile(self.dm))
        # Streamlit has just updated this value and calls on_change first.
        state[selector_key]=self.dm
        role_selected(state,selector_key)
        self.assertEqual(state['opened_profile'],self.dm)
        self.assertEqual(state['nav'],PROFILE_PAGE)
        apply_requested_navigation(state)
        self.assertEqual(state['nav'],PROFILE_PAGE)
        self.assertEqual(state['opened_profile'][-1],'Defensive midfielder')

    def test_changing_historical_season_does_not_reuse_stale_role(self):
        state={}
        request_profile(state,self.dm)
        alt=('ita','2425',123,'Central midfielder')
        request_profile(state,alt)
        self.assertEqual(state[selector_key_for_profile(alt)],alt)
        self.assertNotEqual(selector_key_for_profile(alt),selector_key_for_profile(self.cm))
        request_profile(state,self.cm)
        self.assertEqual(state[selector_key_for_profile(self.cm)],self.cm)

    def test_reject_cross_player_or_season_widget_updates(self):
        state={selector_key_for_profile(self.cm):('ita','2425',123,'Central midfielder')}
        with self.assertRaisesRegex(ValueError,'selector player-season'):
            role_selected(state,selector_key_for_profile(self.cm))

    def test_reject_legacy_three_part_identity(self):
        with self.assertRaisesRegex(ValueError,'requires'):
            request_profile({},('ita','2526',123))

    def test_app_selectbox_updates_immediately_and_nav_before_radio(self):
        src=(Path(__file__).resolve().parents[1]/'streamlit_app_v4.py').read_text(encoding='utf-8')
        tree=ast.parse(src)
        methods={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertIn('on_position_selected',methods)
        full=ast.get_source_segment(src,methods['full_profile'])
        main=ast.get_source_segment(src,methods['main'])
        self.assertIn('on_change=on_position_selected',full)
        self.assertNotIn('View selected position',full)
        self.assertIn('page = sidebar_navigation()',main)
        nav_path=Path(__file__).resolve().parents[1]/'src/scoutiq_navigation_ui.py'
        nav_src=nav_path.read_text(encoding='utf-8-sig')
        nav_methods={n.name:ast.get_source_segment(nav_src,n) for n in ast.parse(nav_src).body if isinstance(n,ast.FunctionDef)}
        sidebar=nav_methods['sidebar_navigation']
        self.assertLess(sidebar.index('sync_navigation(st.session_state)'),sidebar.index('st.sidebar.button('))
        self.assertIn('apply_requested_navigation(state)',nav_methods['sync_navigation'])
        self.assertNotIn("key='nav'",sidebar)
        self.assertNotIn("st.session_state['nav'] =",src)

if __name__ == '__main__':
    unittest.main()
