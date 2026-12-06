import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.scoutiq_report_intelligence_v21 import build_report, pair_bands
from src.scoutiq_report_intelligence_v21_batch import audit, regenerate, file_hash, evidence_mismatch_count
from src.scoutiq_report_batch import dump
from test_scoutiq_report_intelligence import evidence, record

class RefinementTests(unittest.TestCase):
    def checked(self,r):
        d,c=build_report(r);audit(r,d,c);self.assertEqual((d,c),build_report(r));return d,c
    def test_winger_secondary_contrast(self):
        r=record('Winger',[evidence('dribbles_completed_p90',2.837,95.7),evidence('dribble_success_pct_benchmark',100*61/183,25.7,183,61),evidence('dispossessed_p90',1.907,87.2)],1935)
        d,c=self.checked(r);self.assertIn('below the positional median',d['overview']);self.assertIn('does not establish',d['overview']);self.assertTrue(any(x['rule']=='pair.winger.dribbling_efficiency_turnovers' for x in c))
        self.assertFalse(any(x['section'] in ('strengths','investigate') and set(x['metrics'])&{'dribbles_completed_p90','dispossessed_p90','dribble_success_pct_benchmark'} for x in c))
    def test_threshold_bounds(self):
        a=evidence('dribbles_completed_p90',3,80)
        self.assertEqual(pair_bands(a,evidence('dribble_success_pct_benchmark',40,30,100,40)),('high','lower',True))
        self.assertIsNone(pair_bands(a,evidence('dribble_success_pct_benchmark',40,30.1,100,40)))
        self.assertIsNone(pair_bands(evidence('progressive_passes_p90',8,90),evidence('pass_accuracy_pct_benchmark',80,25,100,80)))
    def test_zero_adverse_short_sample(self):
        for minutes in (1,63,179):
            d,c=self.checked(record('Attacking midfielder',[evidence('dispossessed_p90',0,0)],minutes));self.assertIn('cannot establish reliability',d['context']);self.assertFalse(any(x['section']=='strengths' for x in c))
        d,c=self.checked(record('Attacking midfielder',[evidence('dispossessed_p90',0,0)],180));self.assertTrue(any(x['section']=='strengths' for x in c))
    def test_zero_adverse_pair_excluded(self):
        d,c=self.checked(record('Winger',[evidence('dribbles_completed_p90',5,90),evidence('dispossessed_p90',0,0)],60));self.assertFalse(any(x['rule'].startswith('pair.') for x in c))
    def test_missing_ratio(self):
        d,c=self.checked(record('Winger',[evidence('dribbles_completed_p90',3,90),evidence('dribble_success_pct_benchmark',None,None)],86));self.assertFalse(any('dribble_success_pct_benchmark' in x['metrics'] for x in c))
    def test_overlapping_scoring_families(self):
        r=record('Striker',[evidence('goals_p90',.8,95),evidence('non_penalty_goals_p90',.8,95),evidence('xg_p90',.5,90),evidence('npxg_p90',.5,90)])
        d,c=self.checked(r);self.assertEqual(sum(x['rule'].startswith('pair.') for x in c),1);self.assertIn('+0.300',d['context'])
    def test_gk_missing_benchmark_zero_claims(self):
        d,c=self.checked(record('Goalkeeper',[evidence('claims_p90',0,None),evidence('claims_failed_p90',0,None),evidence('saves_p90',6,95)]));self.assertIn('claiming ability cannot be assessed',d['context']);self.assertIn('workload',d['context']);self.assertFalse(any(x['section']=='strengths' for x in c))
    def test_reverse_direction_rejected(self):
        e=evidence('goals_p90',2,99);e['direction']='lower'
        with self.assertRaises(ValueError):build_report(record('Striker',[e]))
    def test_no_overlap_and_caveat(self):
        d,c=self.checked(record('Central midfielder',[evidence('progressive_passes_p90',8,95),evidence('pass_accuracy_pct_benchmark',90,95,100,90),evidence('ball_recoveries_p90',8,90)],500));self.assertIn('preliminary',d['overview']);self.assertNotIn('raw percentile',d['overview'])
    def test_readonly_regeneration(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'report data # 100%';p.mkdir();old=p/'reports_v2_private.sqlite';db=sqlite3.connect(old)
            db.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT,claims TEXT);')
            db.executemany('INSERT INTO meta VALUES (?,?)',[('version','scouting-intelligence-2.0'),('complete','1')])
            r=record('Winger',[evidence('dribbles_completed_p90',4,95),evidence('dispossessed_p90',0,0)],63)
            from src.scoutiq_report_intelligence import build_report as v2
            d,c=v2(r);k=dump(r['key']);db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?)',(k,r['key'][3],r['sample'],dump(r),dump(d),dump(c)));db.commit();db.close()
            with (p/'original_review_v2_private.csv').open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=['review_id','cohort','profile_key','evidence','v2_report']);w.writeheader();w.writerow(dict(review_id='original-001',cohort='original',profile_key=k,evidence=dump(r['evidence']),v2_report=dump(d)))
            h=file_hash(old);s=regenerate(old,p/'new');self.assertEqual(h,file_hash(old));self.assertEqual(s['profiles'],1);self.assertEqual(s['evidence_mismatches'],0);self.assertEqual(s['review_counts']['original'],1)
            db=sqlite3.connect(p/'new/reports_v21_private.sqlite')
            try:self.assertEqual(db.execute('SELECT evidence FROM reports').fetchone()[0],dump(r))
            finally:db.close()
    def test_exact_evidence_comparison(self):
        from contextlib import closing
        with closing(sqlite3.connect(':memory:')) as old, closing(sqlite3.connect(':memory:')) as new:
            try:
                for db in (old,new):
                    db.execute('CREATE TABLE reports(k TEXT PRIMARY KEY, role TEXT, sample TEXT, evidence TEXT)')
                rows=[('a','Winger','Limited','{"value":1}'),('b','Striker','Standard','{"value":2}')]
                old.executemany('INSERT INTO reports VALUES (?,?,?,?)',rows)
                new.executemany('INSERT INTO reports VALUES (?,?,?,?)',reversed(rows))
                self.assertEqual(evidence_mismatch_count(old,new),0)
                new.execute('UPDATE reports SET evidence=? WHERE k=?',('{"value": 1}','a'))
                self.assertEqual(evidence_mismatch_count(old,new),1)
                new.execute('UPDATE reports SET evidence=? WHERE k=?',('{"value":1}','a'))
                new.execute('DELETE FROM reports WHERE k=?',('b',))
                self.assertEqual(evidence_mismatch_count(old,new),1)
                self.assertEqual(evidence_mismatch_count(new,old),1)
            finally:
                old.rollback();new.rollback()
    def test_incomplete_database_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);db=sqlite3.connect(p/'bad.sqlite');db.execute('CREATE TABLE meta(k TEXT,v TEXT)');db.commit();db.close()
            with self.assertRaises(ValueError):regenerate(p/'bad.sqlite',p/'new')
            self.assertFalse((p/'new').exists())
if __name__=='__main__':unittest.main()
