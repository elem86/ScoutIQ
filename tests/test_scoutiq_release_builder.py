import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_release import plan, build_archive, safe_file
from check_release_runtime import verify_manifest

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.root=Path(self.temp.name)
        self.cat='data/processed/scoutiq_report_preparation/intelligence_v21/test/reports_v21_private.sqlite'
        self.allow={'code':['streamlit_app_v4.py'],'data':['data/processed/index.parquet'],'support':['README.md']}
        self.names=[self.cat,*self.allow['data'],*self.allow['code'],*self.allow['support']]
        for n in self.names+['data/processed/scoutiq_workspace.sqlite','.env','archived_ai.sqlite']:
            p=self.root/n; p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(n.encode())
        self.report={'checks':{k:{'status':'ok'} for k in ('catalogue','startup_fingerprints','catalogue_source_signature')},'missing_or_unsafe':[],'files':[{'path':x} for x in self.allow['data']+[self.cat]],'static_import_inventory':{'local_modules':self.allow['code']}}
    def test_only_allowlist(self):
        self.assertEqual(plan(self.root,self.report,self.allow),sorted(self.names))
    def test_archive_and_manifest(self):
        names=plan(self.root,self.report,self.allow); out=build_archive(self.root,names,self.root/'dist/test.zip')
        with zipfile.ZipFile(out) as z:
            self.assertEqual(set(z.namelist()),set(names)|{'RELEASE_MANIFEST.json'});self.assertIsNone(z.testzip());z.extractall(self.root/'clean')
        verify_manifest(self.root/'clean')
        (self.root/'clean/README.md').write_text('tampered')
        with self.assertRaises(ValueError):verify_manifest(self.root/'clean')
        with self.assertRaises(FileExistsError):build_archive(self.root,names,out)
    def test_reject_extra_data(self):
        self.report['files'].append({'path':'data/processed/scoutiq_workspace.sqlite'})
        with self.assertRaises(ValueError):plan(self.root,self.report,self.allow)
    def test_failed_check(self):
        self.report['checks']['catalogue_source_signature']['status']='error'
        with self.assertRaises(ValueError):plan(self.root,self.report,self.allow)
    def test_reject_unsafe_path(self):
        for p in ('../outside','/tmp/file','C:/file','data\\file'):
            with self.subTest(p=p), self.assertRaises(ValueError):safe_file(self.root,p)
    def test_sidecar(self):
        Path(str(self.root/self.cat)+'-wal').touch()
        with self.assertRaises(ValueError):plan(self.root,self.report,self.allow)
    def test_changed_module_list(self):
        self.report['static_import_inventory']={'local_modules':['extra.py']}
        with self.assertRaises(ValueError):plan(self.root,self.report,self.allow)
    def test_missing_file(self):
        (self.root/'README.md').unlink()
        with self.assertRaises(ValueError):plan(self.root,self.report,self.allow)
if __name__=='__main__':unittest.main()
