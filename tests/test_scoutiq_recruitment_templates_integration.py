import ast
import tempfile
import unittest
from pathlib import Path
from scripts.install_recruitment_templates import patch_source, install, IMPORT, PANEL, SAVE, SEARCH, ANCHOR

ROOT=Path(__file__).resolve().parents[1]

class IntegrationTests(unittest.TestCase):
    def original(self):
        s=(ROOT/'src/scoutiq_criteria_ui.py').read_text(encoding='utf-8-sig')
        return s.replace(IMPORT+'\n','').replace(PANEL+'\n','').replace(SAVE+'\n','')
    def test_additive_exact_and_idempotent(self):
        s=self.original(); p=patch_source(s); ast.parse(p)
        self.assertEqual(p.replace(IMPORT+'\n','').replace(PANEL+'\n','').replace(SAVE+'\n',''),s)
        self.assertEqual(patch_source(p),p)
        self.assertLess(p.index(PANEL),p.index("role=a.selectbox")); self.assertLess(p.index(SAVE),p.index(SEARCH))
    def test_unknown_and_partial_refused(self):
        s=self.original()
        for bad in [s.replace(ANCHOR,'# removed'),s.replace(SEARCH,'    pass'),s.replace(ANCHOR,ANCHOR+'\n'+IMPORT)]:
            with self.assertRaises(ValueError): patch_source(bad)
    def test_install_backup_crlf_bom_and_idempotence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'src').mkdir(); (root/'sql').mkdir()
            for f in ['src/scoutiq_recruitment_templates.py','src/scoutiq_recruitment_templates_ui.py','sql/03_create_recruitment_templates.sql']:
                (root/f).touch()
            path=root/'src/scoutiq_criteria_ui.py'; data=self.original().replace('\n','\r\n').encode('utf-8-sig'); path.write_bytes(data)
            backup=install(root); self.assertEqual(backup.read_bytes(),data); self.assertTrue(path.read_bytes().startswith(b'\xef\xbb\xbf')); self.assertIn(b'\r\n',path.read_bytes())
            self.assertIsNone(install(root))
    def test_signed_sources_unchanged(self):
        # Installer targets only criteria_ui, not the report signature inputs or main app.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'src').mkdir(); (root/'sql').mkdir()
            for f in ['src/scoutiq_recruitment_templates.py','src/scoutiq_recruitment_templates_ui.py','sql/03_create_recruitment_templates.sql']:
                (root/f).touch()
            (root/'src/scoutiq_criteria_ui.py').write_text(self.original(),encoding='utf-8')
            files=['src/scoutiq_criteria_search.py','src/scoutiq_report_batch.py','src/scoutiq_nine_role_app_support.py','src/scoutiq_app_support.py','streamlit_app_v4.py']
            for f in files: (root/f).write_bytes(b'unchanged')
            install(root)
            for f in files: self.assertEqual((root/f).read_bytes(),b'unchanged')

if __name__=='__main__': unittest.main()
