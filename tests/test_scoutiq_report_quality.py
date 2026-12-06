import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.scoutiq_report_quality import (SECTIONS,DET_SECTIONS,WEIGHTS,open_readonly,evaluate,score_review,screen,evidence_flags,select_sample,direction_score,safe_cell)

def fixture(i=1,role='Central midfielder',sample='Very limited',minutes=90):
    r=dict(key=['ITA','2526',i,role],player='Fictional player',team='Fictional club',minutes=minutes,sample=sample,evidence=[
        dict(metric='dispossessed_p90',label='Dispossessions / 90',value=4,percentile=95,peers=25,direction='lower'),
        dict(metric='progressive_passes_p90',label='Progressive passes / 90',value=8,percentile=90,peers=25,direction='higher'),
        dict(metric='xa_p90',label='xA / 90',value=None,percentile=None,peers=0,direction='higher')])
    d={s:'Deterministic text.' for s in DET_SECTIONS}
    a=dict(overview='Limited sample.',strengths='High progressive passing.',investigate='Frequent dispossessions warrant review.',video_review='Review positioning.')
    return r,d,a

class QualityTests(unittest.TestCase):
    def test_direction(self):
        r,d,a=fixture(); self.assertEqual(direction_score(r['evidence'][0]),5); self.assertEqual(screen(r,a),set())
        a['strengths']='Dispossessions are a strength.'; self.assertIn('strengths_mentions_opposite_extreme',screen(r,a))
    def test_risk_and_context(self):
        r,d,a=fixture(); a['overview']='Elite pace and leadership.'; a['strengths']='Strong xA.'
        flags=screen(r,a); self.assertTrue({'physical_or_injury_language','mental_or_personality_language','limited_sample_caveat_not_detected','strengths_mentions_unbenchmarked_metric'}<=flags)
        self.assertNotIn('tactical_observation_language',flags) # video suggestions alone not flagged
    def test_invalid_evidence(self):
        r,d,a=fixture(); k=json.dumps(r['key']); self.assertFalse(evidence_flags(k,r['key'][3],r['sample'],r,d))
        r['evidence'][0]['peers']=9; self.assertIn('invalid_percentile_evidence',evidence_flags(k,r['key'][3],r['sample'],r,d))
    def test_stratification(self):
        roles=['GK','CB','CM']; rows=[dict(k=str(i),role=roles[i%3],sample='Limited' if i%2 else 'Standard',flags=['risk'] if i==19 else []) for i in range(30)]
        sample=select_sample(rows,8); self.assertEqual(len({r['k'] for r,_ in sample}),8); self.assertEqual(len({(r['role'],r['sample']) for r,_ in sample}),6); self.assertEqual(sum(t=='stratified' for _,t in sample),6)
        self.assertEqual(sample,select_sample(list(reversed(rows)),8))
    def test_csv_safety(self):
        for v in ('=1','  @cmd','+1','-1','\tfoo'): self.assertTrue(safe_cell(v).startswith("'"))
    def test_readonly_and_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'reports.sqlite'; out=Path(tmp)/'quality'; db=sqlite3.connect(p)
            db.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT); CREATE TABLE llm(k TEXT,model TEXT,digest TEXT,status TEXT,draft TEXT,error TEXT,seconds REAL);')
            db.executemany('INSERT INTO meta VALUES(?,?)',[('complete','1'),('llm_prompt_version:test:digest','qualitative-v2')])
            for i in range(1,4):
                r,d,a=fixture(i); k=json.dumps(r['key']); db.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(k,r['key'][3],r['sample'],json.dumps(r),json.dumps(d)))
                db.execute('INSERT INTO llm VALUES(?,?,?,?,?,?,?)',(k,'test','digest','needs_review' if i<3 else 'error',json.dumps(a) if i<3 else None,None,5))
            db.commit();db.close(); original=p.read_bytes(); db=open_readonly(p)
            with self.assertRaises(sqlite3.OperationalError): db.execute('DELETE FROM reports')
            s=evaluate(db,'test','digest',out,lambda r:fixture()[1]); db.close()
            self.assertEqual(s['deterministic_reports'],3); self.assertEqual(s['deterministic_flagged'],0); self.assertEqual(s['ai_drafts_screened'],2); self.assertEqual(s['manual_sample_size'],2); self.assertEqual(s['text_repetition']['overview']['duplicate_excess'],1); self.assertEqual(p.read_bytes(),original)
            review=out/'manual_review_private.csv'; result=score_review(review); self.assertEqual(result['pending'],2)
            with review.open(encoding='utf-8-sig',newline='') as f:
                reader=csv.DictReader(f); records=list(reader); fields=reader.fieldnames
            manifest=json.loads((out/'review_manifest_private.json').read_text())
            for row in records:
                side=manifest[row['review_id']]['ai_side']; other='B' if side=='A' else 'A'
                for w in WEIGHTS: row[f'{side}_{w}']='4';row[f'{other}_{w}']='2'
                row[f'{side}_critical_error']='yes';row[f'{other}_critical_error']='no';row['preferred']=other
            with review.open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(records)
            result=score_review(review); self.assertEqual(result['overall']['mean_ai_score'],100); self.assertEqual(result['overall']['ai_critical_errors'],2); self.assertEqual(result['overall']['mean_deterministic_score'],50); self.assertFalse(result['automatic_approval']); self.assertEqual(result['overall']['preferences'],{'deterministic':2})
    def test_missing_db(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'absent.sqlite'
            with self.assertRaises(FileNotFoundError): open_readonly(p)
            self.assertFalse(p.exists())

if __name__=='__main__': unittest.main()
