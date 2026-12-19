import csv
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
import pandas as pd
from src.scoutiq_report_intelligence import build_report, ROLE_METRICS, LEXICON, PAIRS, inventory, usable
from src.scoutiq_report_intelligence_batch import regenerate
from src.scoutiq_report_batch import open_store,prepare
from src.scoutiq_report_quality import open_readonly
from src.scoutiq_criteria_search import METRICS,RATIOS
from src.scoutiq_nine_role_similarity import RKEY,ROLE
from src.scoutiq_nine_role_app_support import sample_label


def evidence(m,v,p,attempts=None,successes=None,n=40):
    e=dict(metric=m,value=v,percentile=p,peers=n,direction=METRICS[m][1])
    if m in RATIOS: e.update(attempts=attempts,successes=successes)
    return e

def record(role,ev,minutes=1000):
    return dict(key=['ita','2526',1,role],minutes=minutes,sample=sample_label(minutes),evidence=ev,ml_ready=False)

class IntelligenceTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(ROLE_METRICS),9)
        self.assertTrue(all(m in METRICS and m in LEXICON for v in ROLE_METRICS.values() for m in v))
        self.assertTrue(all(a in LEXICON and b in LEXICON for a,b,_ in PAIRS))
        self.assertGreater(inventory()['pair_band_branches'],100)
    def test_dispossession_direction(self):
        r=record('Winger',[evidence('dispossessed_p90',5,100)])
        d,c=build_report(r)
        self.assertTrue(any(x['section']=='investigate' and 'dispossessed_p90' in x['metrics'] for x in c))
        self.assertFalse(any(x['section']=='strengths' for x in c))
        self.assertIn('relatively high recorded possession-loss',d['investigate'])
    def test_low_dispossession_not_retention_ability(self):
        d,c=build_report(record('Winger',[evidence('dispossessed_p90',0,1)]))
        self.assertIn('Opportunity volume',d['strengths'])
        self.assertNotIn('ability to maintain',d['strengths'])
    def test_xg_is_chance_output_not_finishing(self):
        d,c=build_report(record('Striker',[evidence('xg_p90',.6,89),evidence('goals_p90',0,2)],259))
        self.assertIn('Relative ranks alone do not establish finishing',d['overview'])
        self.assertIn('expected scoring output',d['strengths'])
        self.assertIn('preliminary',d['overview'])
        self.assertFalse(any(x['rule'].startswith('difference.') for x in c))
    def test_missing_tackle_efficiency(self):
        d,c=build_report(record('Defensive midfielder',[evidence('tackles_won_p90',0,1),evidence('tackle_success_pct_benchmark',None,None)],86))
        self.assertFalse(any('tackle_success_pct_benchmark' in x['metrics'] for x in c))
        self.assertIn('Missing evidence is not zero',d['limitations'])
    def test_dribble_volume_vs_efficiency(self):
        r=record('Winger',[evidence('dribbles_completed_p90',3,96),evidence('dribble_success_pct_benchmark',40,15,100,40),evidence('dispossessed_p90',4,87)],1935)
        d,c=build_report(r)
        self.assertIn('low share of attempts completed',d['overview'])
        self.assertIn('dribble success percentage',d['investigate'])
        self.assertIn('dispossessions',d['investigate'])
    def test_gk_zero_claims(self):
        d,c=build_report(record('Goalkeeper',[evidence('claims_p90',0,0),evidence('claims_failed_p90',0,0),evidence('saves_p90',6,95)]))
        self.assertIn('claiming ability cannot be assessed',d['context'])
        self.assertIn('workload',d['context'])
        self.assertFalse(any(x['section']=='strengths' for x in c))
    def test_opportunity_guard(self):
        for e in [evidence('pass_accuracy_pct_benchmark',100,99,5,5),evidence('pass_accuracy_pct_benchmark',100,99,None,None),evidence('pass_accuracy_pct_benchmark',100,99,30,20)]: self.assertFalse(usable(e))
        self.assertTrue(usable(evidence('pass_accuracy_pct_benchmark',90,99,30,27)))
    def test_actual_difference_not_percentile_gap(self):
        d,c=build_report(record('Striker',[evidence('non_penalty_goals_p90',.3,90),evidence('npxg_p90',.4,10)]))
        self.assertIn('-0.100',d['context'])
        self.assertNotIn('overperformance',d['context'])
    def test_irrelevant_cb_xg(self):
        d,c=build_report(record('Centre-back',[evidence('xg_p90',0,0),evidence('aerials_won_p90',4,90)]))
        self.assertFalse(any('xg_p90' in x['metrics'] for x in c))
    def test_middle_range_overview(self):
        d,c=build_report(record('Central midfielder',[evidence('progressive_passes_p90',4,50)]))
        self.assertIn('middle range',d['overview'])
        self.assertNotIn('No selected combined pattern',d['overview'])
    def test_low_peer_and_invalid_direction(self):
        d,c=build_report(record('Striker',[evidence('goals_p90',2,99,n=3)])); self.assertFalse(c)
        e=evidence('goals_p90',2,99);e['direction']='lower'
        with self.assertRaises(ValueError): build_report(record('Striker',[e]))
    def test_deterministic_and_links(self):
        r=record('Central midfielder',[evidence('progressive_passes_p90',8,95),evidence('pass_accuracy_pct_benchmark',90,95,100,90)])
        a=build_report(r);self.assertEqual(a,build_report(r))
        for c in a[1]: self.assertIn(c['text'],a[0][c['section']])
    def test_batch_preserves_old_and_separates_unseen(self):
        frame=pd.DataFrame([dict(comp='ita',season='2526',player_id=i,**{ROLE:'Central midfielder'},minutes=900,progressive_passes=i,passes=100,passes_completed=75+i,dispossessed=12-i) for i in range(12)])
        raw=frame.set_index(RKEY)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);path=p/'old.sqlite';db=open_store(path,'sig');prepare(db,raw,frame)
            k=db.execute('SELECT k FROM reports ORDER BY k LIMIT 1').fetchone()[0]
            db.execute('INSERT INTO llm VALUES (?,?,?,?,?,?,?)',(k,'model','d','needs_review','{}',None,1));db.commit();db.close()
            old=open_readonly(path);before=hashlib.sha256(path.read_bytes()).hexdigest()
            review=p/'review.csv'
            with review.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=['profile_key']);w.writeheader();w.writerow({'profile_key':k})
            s=regenerate(raw,old,p/'new',review,3,'sig')
            self.assertEqual(s['profiles'],12);self.assertEqual(s['original_review_count'],1);self.assertEqual(s['unseen_review_count'],3)
            with (p/'new/unseen_review_v2_private.csv').open(encoding='utf-8-sig') as f: self.assertNotIn(k,[r['profile_key'] for r in csv.DictReader(f)])
            self.assertEqual(before,hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertTrue((p/'new/reports_v2_private.sqlite').is_file())
            altered=raw.copy(); altered.loc[altered.index[0],'progressive_passes']=999
            with self.assertRaisesRegex(ValueError,'Original evidence mismatch'): regenerate(altered,old,p/'bad')
            self.assertFalse((p/'bad/reports_v2_private.sqlite').exists());old.close()

if __name__=='__main__': unittest.main()
