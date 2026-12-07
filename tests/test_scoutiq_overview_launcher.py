import ast
from pathlib import Path
import unittest
from src.scoutiq_overview_launcher import ACTIONS, queue_action
from src.scoutiq_nine_role_navigation import apply_requested_navigation, REQUEST_KEY
from scripts.install_overview_launcher import patch_source, IMPORT, HOOK
ROOT=Path(__file__).resolve().parents[1]
class OverviewTests(unittest.TestCase):
    def test_five_valid_destinations(self):
        source=(ROOT/'streamlit_app_v4.py').read_text(encoding='utf-8-sig')
        nav=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Call) and any(k.arg=='key' and isinstance(k.value,ast.Constant) and k.value.value=='nav' for k in n.keywords))
        pages=ast.literal_eval(nav.args[1]); self.assertEqual(len(ACTIONS),5); self.assertEqual(len(set(v[0] for v in ACTIONS.values())),5)
        for action,(page,_) in ACTIONS.items():
            self.assertIn(page,pages); state={'nav':'Overview'}; queue_action(state,action); self.assertEqual(state['nav'],'Overview'); apply_requested_navigation(state); self.assertEqual(state['nav'],page); self.assertNotIn(REQUEST_KEY,state)
    def test_invalid_action(self):
        with self.assertRaises(ValueError): queue_action({},'not a task')
    def test_patch(self):
        source=(ROOT/'streamlit_app_v4.py').read_text(encoding='utf-8-sig').replace(IMPORT+'\n','').replace(HOOK+'\n',''); patched=patch_source(source)
        self.assertEqual(patch_source(patched),patched); self.assertEqual(patched.replace(IMPORT+'\n','').replace(HOOK+'\n',''),source)
        with self.assertRaises(ValueError): patch_source(source.replace("st.title('Recruitment overview')","st.title('Unknown')"))
