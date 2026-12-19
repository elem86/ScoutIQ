"""Read-only legacy signature and exact-role export regression tests."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from src import scoutiq_report_batch as batch
from src.scoutiq_report_source_verification import signature_paths, signature_candidates, verified_signature
from src.scoutiq_written_reports import VERSION, SECTIONS, ReportUnavailable, load_assessment
from src.scoutiq_season_reports import require_position_assessment
from src.scoutiq_nine_role_app_support import profile_key
from test_scoutiq_reports import profile, metrics, TOTALS
from src.scoutiq_reports import season_player_report


class WrittenExportRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'data space #'
        self.paths = signature_paths(self.root)
        for i, p in enumerate(self.paths):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((f'file {i}\nsecond line\n').encode())
        # Reproduce the exact legacy signing implementation with fixture sources.
        with patch.object(batch, '__file__', str(self.paths[4])):
            self.original = batch.source_signature(self.root)
        self.db = self.root / 'reports.sqlite'
        self.rows = [profile(role=role, minutes=mins) for role,mins in [
            ('Wide defensive role',1422),('Central midfielder',759),
            ('Attacking midfielder',627),('Winger',180)]]
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT,claims TEXT);')
            db.executemany('INSERT INTO meta VALUES (?,?)',[('version',VERSION),('complete','1'),('original_signature',self.original)])
            for row in self.rows:
                k=profile_key(row); sample='Fictional sample'
                ev=dict(key=list(k),minutes=float(row.minutes),sample=sample,evidence=[])
                draft={section:f'Fictional {k[3]} {section}; preliminary assessment.' for section,_ in SECTIONS}
                db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?)',(json.dumps(list(k)),k[3],sample,json.dumps(ev),json.dumps(draft),'[]'))
            db.commit()

    def load(self,row):
        sig=verified_signature(self.db,signature_candidates(self.root))
        return load_assessment(self.db,profile_key(row),row.minutes,sig)

    def test_legacy_digest_exact(self):
        self.assertIn(self.original,signature_candidates(self.root))
        self.assertEqual(verified_signature(self.db,signature_candidates(self.root)),self.original)

    def test_mixed_windows_line_endings(self):
        for p in self.paths[4:7]:
            p.write_bytes(p.read_bytes().replace(b'\n',b'\r\n'))
        with patch.object(batch,'__file__',str(self.paths[4])):
            self.assertNotEqual(batch.source_signature(self.root),self.original)
        before=self.db.read_bytes()
        self.assertEqual(verified_signature(self.db,signature_candidates(self.root)),self.original)
        self.assertEqual(before,self.db.read_bytes())

    def test_source_content_change_rejected(self):
        self.paths[5].write_bytes(b'changed actual source\n')
        with self.assertRaisesRegex(ReportUnavailable,'source signature mismatch'):
            self.load(self.rows[0])

    def test_data_line_endings_not_normalized(self):
        p=self.paths[1];p.write_bytes(p.read_bytes().replace(b'\n',b'\r\n'))
        with self.assertRaisesRegex(ReportUnavailable,'source signature mismatch'):
            self.load(self.rows[0])

    def test_all_four_roles_load_and_export(self):
        for p in self.paths[4:]:p.write_bytes(p.read_bytes().replace(b'\n',b'\r\n'))
        plan=[];details={}
        for row in self.rows:
            k=profile_key(row)
            a=require_position_assessment(row,self.load)
            self.assertEqual(a.key,k)
            self.assertIn(k[3],a.draft['overview'])
            plan.append(dict(key=k,role=k[3],minutes=float(row.minutes),status='Included'))
            details[k]=dict(row=row,ready=row.minutes>=759,totals=TOTALS,metrics=metrics(),assessment=a)
        self.assertEqual(len(details),4)
        self.assertTrue(season_player_report(self.rows[0],plan,details).startswith(b'%PDF-'))

    def test_missing_or_mismatched_role_blocks_requested_export(self):
        row=self.rows[-1]
        for loader in (lambda r: None,lambda r:self.load(self.rows[0])):
            with self.assertRaisesRegex(ReportUnavailable,'Winger:'):
                require_position_assessment(row,loader)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute('DELETE FROM reports WHERE role=?',('Winger',));db.commit()
        with self.assertRaisesRegex(ReportUnavailable,'Winger: No written assessment'):
            require_position_assessment(row,self.load)

if __name__=='__main__': unittest.main()
