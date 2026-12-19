import ast
import tempfile
import unittest
from pathlib import Path
from scripts.install_historical_analysis import patch_source, install, IMPORT, CALL

SOURCE='''from src.scoutiq_visual_ui import visual_page, extended_profile_panel
from src.scoutiq_custom_similarity import weighted_similarity

def full_profile(engine, profiles):
    q, raw = object(), object()
    profile_card(q)
    show_recorded_position_usage(q)
    written_report_panel(ROOT,q)
    extended_profile_panel(q, raw, profiles)
    profile_report_panel(engine,q,raw,scouting,ml_ready,lambda: load_position_usage(str(ROOT)),assessment=assessment)
    similar_players_preview(engine, q, raw, ml_ready)

def recruitment(engine, profiles):
    return weighted_similarity(engine, key, cfg, weights)
'''

class HistoryIntegrationTests(unittest.TestCase):
    def test_only_two_lines_added(self):
        out=patch_source(SOURCE); ast.parse(out)
        self.assertEqual(out.replace(IMPORT+'\n','').replace(CALL+'\n',''),SOURCE)
        self.assertEqual(patch_source(out),out)
    def test_partial_and_unknown_rejected(self):
        for s in [SOURCE.replace('    show_recorded_position_usage(q)','    other(q)'),SOURCE.replace('    extended_profile_panel(q, raw, profiles)','    other(q)'),IMPORT+'\n'+SOURCE]:
            with self.assertRaises(ValueError): patch_source(s)
    def test_backup_and_crlf(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); (root/'src').mkdir()
            for f in ('scoutiq_history.py','scoutiq_history_ui.py'): (root/'src'/f).touch()
            app=root/'streamlit_app_v4.py'; old=SOURCE.replace('\n','\r\n').encode(); app.write_bytes(old)
            backup=install(root); self.assertEqual(backup.read_bytes(),old)
            new=app.read_bytes(); self.assertIn(b'\r\n',new); self.assertIsNone(install(root)); self.assertEqual(app.read_bytes(),new)
            backup.unlink(); backup.parent.rmdir()

if __name__=='__main__': unittest.main()
