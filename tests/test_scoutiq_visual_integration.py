import ast
import tempfile
import unittest
from pathlib import Path
from scripts.install_visual_analysis import patch_source, install

SOURCE = '''from src.scoutiq_criteria_ui import recruitment_criteria_page
from src.scoutiq_custom_similarity import weighted_similarity

def full_profile(engine, profiles):
    q, raw = object(), object()
    written_report_panel(ROOT,q)
    profile_report_panel(engine,q,raw,scouting,ml_ready,lambda: load_position_usage(str(ROOT)),assessment=assessment)
    similar_players_preview(engine, q, raw, ml_ready)

def recruitment(engine, profiles):
    return weighted_similarity(engine, key, cfg, weights)

def main():
    page = st.sidebar.radio('Navigation', ['Overview','Player profile','Recruitment search','Watchlists'], key='nav')
    if page in ('Player profile','Recruitment search','Watchlists'):
        raw = raw_for_ui()
        profiles = scouting_catalog(profiles, raw)
    if page == 'Recruitment search':
        recruitment_criteria_page(profiles, raw, open_profile, save_profile_button)
        return
    if page == 'Watchlists':
        watchlists_page(engine, profiles, picker, open_profile, raw_for_ui, lambda: load_position_usage(str(ROOT)), ROOT)
        return
'''

class IntegrationTests(unittest.TestCase):
    def test_preserve_prior_features(self):
        out=patch_source(SOURCE)
        ast.parse(out)
        for line in SOURCE.splitlines():
            if 'st.sidebar.radio' not in line and 'if page in' not in line:
                self.assertIn(line,out)
        self.assertIn("'Visual analysis', 'Watchlists'",out)
        self.assertIn('visual_page(profiles, raw, open_profile, save_profile_button)',out)
        self.assertIn('extended_profile_panel(q, raw, profiles)',out)
    def test_idempotent(self):
        once=patch_source(SOURCE)
        self.assertEqual(once,patch_source(once))
    def test_partial_rejected(self):
        with self.assertRaises(ValueError): patch_source(SOURCE.replace('def main():','def main():\n    visual_page()'))
    def test_unknown_rejected(self):
        with self.assertRaises(ValueError): patch_source(SOURCE.replace('profile_report_panel(', 'other_panel('))
    def test_crlf_and_backup(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); (root/'src').mkdir()
            for f in ('scoutiq_visual_ui.py','scoutiq_visual_analysis.py'):(root/'src'/f).touch()
            app=root/'streamlit_app_v4.py'; old=SOURCE.replace('\n','\r\n').encode();app.write_bytes(old)
            backup=install(root)
            self.assertEqual(backup.read_bytes(),old)
            self.assertIn(b'\r\n',app.read_bytes())
            current=app.read_bytes();self.assertIsNone(install(root)); self.assertEqual(app.read_bytes(),current)
            backup.unlink(); backup.parent.rmdir()

if __name__=='__main__': unittest.main()
