"""Synthetic fixtures; do not use the private catalogue for regression tests."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from dataclasses import replace
from src.scoutiq_written_reports import (load_assessment, latest_catalogue, evidence_rows,
    ReportUnavailable, SECTIONS, VERSION)
from src.scoutiq_report_intelligence_v21_batch import file_hash
from test_scoutiq_reports import profile, metrics, TOTALS, USAGE
from src.scoutiq_reports import player_report

KEY=('ita','2526',1,'Attacking midfielder')
SIG='test-signature'

class WrittenReportsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'space # 100%';self.path=self.root/'data/processed/scoutiq_report_preparation/intelligence_v21/20261206T000000Z/reports_v21_private.sqlite';self.path.parent.mkdir(parents=True)
        self.record=dict(key=list(KEY),minutes=627,sample='Emerging',evidence=[dict(metric='xa_p90',label='xA / 90',value=.15,percentile=75,peers=100,direction='higher'),dict(metric='missing',label='Missing metric',value=None,percentile=None,peers=0,direction='higher')])
        self.draft={s:'Synthetic '+label for s,label in SECTIONS};self.draft['overview']='Limited positional exposure makes the findings preliminary.';self.draft['strengths']='Synthetic creative contribution.'
        self.claims=[dict(rule='metric.xa',section='strengths',metrics=['xa_p90'],text=self.draft['strengths'])]
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT,claims TEXT);')
            db.executemany('INSERT INTO meta VALUES (?,?)',[('version',VERSION),('complete','1'),('original_signature',SIG)])
            db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?)',(json.dumps(list(KEY)),KEY[3],'Emerging',json.dumps(self.record),json.dumps(self.draft),json.dumps(self.claims)));db.commit()
    def load(self,**kwargs):
        args=dict(path=self.path,key=KEY,minutes=627,source_signature=SIG);args.update(kwargs);return load_assessment(**args)
    def update(self,sql,args=()):
        with closing(sqlite3.connect(self.path)) as db: db.execute(sql,args);db.commit()
    def test_readonly_lookup(self):
        h=file_hash(self.path);a=self.load();self.assertEqual(a.key,KEY);self.assertEqual(a.draft,self.draft);self.assertEqual(file_hash(self.path),h);self.assertEqual(len(evidence_rows(a)),1);self.assertEqual(evidence_rows(a)[0]['Value'],.15)
    def test_latest_catalogue(self):
        self.assertEqual(latest_catalogue(self.root),self.path)
        with self.assertRaises(ReportUnavailable):latest_catalogue(self.root/'nonexistent')
    def test_wrong_exact_key(self):
        for key in [('ita','2425',1,KEY[3]),('ita','2526',1,'Winger'),('eng','2526',1,KEY[3]),('ita','2526',2,KEY[3])]:
            with self.assertRaises(ReportUnavailable):self.load(key=key)
    def test_minutes_mismatch(self):
        with self.assertRaises(ReportUnavailable):self.load(minutes=626)
    def test_stale_signature(self):
        with self.assertRaises(ReportUnavailable):self.load(source_signature='changed')
    def test_incomplete(self):
        self.update("UPDATE meta SET v='0' WHERE k='complete'")
        with self.assertRaises(ReportUnavailable):self.load()
    def test_corrupt_claim(self):
        self.claims[0]['metrics']=['absent'];self.update('UPDATE reports SET claims=?',(json.dumps(self.claims),))
        with self.assertRaises(ReportUnavailable):self.load()
    def test_missing_caveat(self):
        self.draft['overview']='No caveat';self.update('UPDATE reports SET draft=?',(json.dumps(self.draft),))
        with self.assertRaises(ReportUnavailable):self.load()
    def test_optional_pdf_and_exact_identity(self):
        a=self.load();p=profile();data=player_report(p,TOTALS,metrics(),USAGE,ml_ready=False,assessment=a)
        self.assertTrue(data.startswith(b'%PDF-'));self.assertTrue(player_report(p,TOTALS,metrics(),USAGE,ml_ready=False).startswith(b'%PDF-'))
        with self.assertRaises(ReportUnavailable):player_report(profile(2),TOTALS,metrics(),USAGE,ml_ready=False,assessment=a)
    def test_content_changes_fingerprint(self):
        a=self.load();self.draft['context']='Updated fictional context';self.update('UPDATE reports SET draft=?',(json.dumps(self.draft),));self.assertNotEqual(a.fingerprint,self.load().fingerprint)

if __name__=='__main__':unittest.main()
