import ast
from pathlib import Path
import unittest
from src.scoutiq_overview_launcher import ACTIONS, queue_action
from src.scoutiq_navigation_ui import PAGE_GROUP, sync_navigation, EXPANDED_KEY, GROUPS
from src.scoutiq_nine_role_navigation import apply_requested_navigation, REQUEST_KEY
from scripts.install_overview_launcher import patch_source, IMPORT, HOOK
ROOT=Path(__file__).resolve().parents[1]
class OverviewTests(unittest.TestCase):
    def test_five_valid_destinations(self):
        source=(ROOT/'streamlit_app_v4.py').read_text(encoding='utf-8-sig')
        methods={n.name:ast.get_source_segment(source,n) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
        self.assertIn('sidebar_navigation()',methods['main'])
        self.assertIn('overview_launcher()',methods['overview'])
        pages=PAGE_GROUP; self.assertEqual(len(ACTIONS),5); self.assertEqual(len(set(v[0] for v in ACTIONS.values())),5)
        for action,(page,_) in ACTIONS.items():
            self.assertIn(page,pages); state={'nav':'Overview'}; queue_action(state,action); self.assertEqual(state['nav'],'Overview'); self.assertEqual(sync_navigation(state),page); self.assertEqual(state['nav'],page); self.assertNotIn(REQUEST_KEY,state)
            group=PAGE_GROUP[page]; self.assertEqual(state[EXPANDED_KEY],group if len(GROUPS[group])>1 else None)
    def test_invalid_action(self):
        with self.assertRaises(ValueError): queue_action({},'not a task')
    def test_patch(self):
        # Historical installer is tested against its supported pre-consolidation input.
        source="from src.scoutiq_criteria_ui import recruitment_criteria_page\n\ndef overview(engine, profiles):\n    st.title('Recruitment overview')\n    st.write('Overview statistics')\n"; patched=patch_source(source)
        self.assertEqual(patch_source(patched),patched); self.assertEqual(patched.replace(IMPORT+'\n','').replace(HOOK+'\n',''),source)
        with self.assertRaises(ValueError): patch_source(source.replace("st.title('Recruitment overview')","st.title('Unknown')"))
