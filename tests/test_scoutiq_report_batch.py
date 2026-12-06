import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY,ROLE
from src.scoutiq_report_batch import (evidence_rows,deterministic_report,balanced_sample,validate_draft,open_store,prepare,batch_refine,export_review,SECTIONS)

class ReportBatchTests(unittest.TestCase):
    def fixture(self):
        rows=[]
        for i in range(12):
            rows.append(dict(comp='ITA',season='2526',player_id=i,**{ROLE:'Central midfielder'},minutes=900,progressive_passes=i,dispossessed=12-i,passes=30,passes_completed=20,player=f'P{i}',ml_ready=True))
        rows.append(dict(comp='ITA',season='2526',player_id=99,**{ROLE:'Central midfielder'},minutes=90,progressive_passes=10,dispossessed=0,passes=5,passes_completed=5,player='P99',ml_ready=False))
        rows.append(dict(comp='ENG',season='2425',player_id=99,**{ROLE:'Central midfielder'},minutes=900,progressive_passes=900,player='P99',ml_ready=False))
        rows.append(dict(comp='ITA',season='2526',player_id=99,**{ROLE:'Winger'},minutes=90,progressive_passes=10,player='P99',ml_ready=False))
        frame=pd.DataFrame(rows)
        return frame.set_index(RKEY),frame
    def test_scope_and_minutes(self):
        raw,cat=self.fixture(); rows=list(evidence_rows(raw,cat)); r=next(r for r in rows if r['key']==['ITA','2526',99,'Central midfielder'])
        d={e['metric']:e for e in r['evidence']}
        self.assertEqual(d['progressive_passes_p90']['peers'],12)
        self.assertEqual(d['progressive_passes_p90']['percentile'],100)
        self.assertIsNone(d['pass_accuracy_pct_benchmark']['value'])
        self.assertIsNone(d['xa_p90']['percentile'])
        self.assertIn('preliminary',deterministic_report(r)['limitations'])
        self.assertIn('lower numeric values preferred',deterministic_report(r)['strengths'])
    def test_no_peer_percentile(self):
        raw,cat=self.fixture(); rows=list(evidence_rows(raw,cat)); r=next(r for r in rows if r['key'][1]=='2425')
        self.assertTrue(all(e['percentile'] is None for e in r['evidence']))
        self.assertIn('No selected directional',deterministic_report(r)['strengths'])
    def test_separate_roles(self):
        raw,cat=self.fixture(); rows=list(evidence_rows(raw,cat)); self.assertEqual(len(rows),15)
        self.assertEqual(len([r for r in rows if r['key'][2]==99]),3)
    def test_sample(self):
        rows=[(str(i),'CM' if i<8 else 'GK','Limited' if i%2 else 'Standard') for i in range(12)]
        out=balanced_sample(rows,4); self.assertEqual(len(set(out)),4)
        self.assertEqual(len({(rows[int(k)][1],rows[int(k)][2]) for k in out}),4)
        self.assertEqual(out,balanced_sample(list(reversed(rows)),4))
    def test_format_guard(self):
        d={s:'Review the available evidence.' for s in SECTIONS}
        self.assertEqual(validate_draft(d),d)
        for bad in ({},dict(d,overview='99 percent'),dict(d,overview='')):
            with self.assertRaises(ValueError): validate_draft(bad)
    def test_checkpoint_resume_and_summary(self):
        raw,cat=self.fixture()
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp); db=open_store(path/'store.sqlite','sig')
            self.assertEqual(prepare(db,raw,cat),15); self.assertEqual(prepare(db,raw,cat),15)
            fake={s:'Review the evidence.' for s in SECTIONS}
            with patch('src.scoutiq_report_batch.refine',return_value=fake) as call:
                batch_refine(db,'test','digest',4,30); self.assertEqual(call.call_count,4)
                batch_refine(db,'test','digest',4,30); self.assertEqual(call.call_count,4)
            export_review(db,path,'test','digest'); self.assertEqual(json.loads((path/'summary.json').read_text())['deterministic_reports'],15)
            db.close()
            with self.assertRaises(ValueError): open_store(path/'store.sqlite','changed')
    def test_failure_checkpoint(self):
        raw,cat=self.fixture()
        with tempfile.TemporaryDirectory() as temp:
            db=open_store(Path(temp)/'store.sqlite','sig'); prepare(db,raw,cat)
            with patch('src.scoutiq_report_batch.refine',side_effect=RuntimeError('offline')) as call:
                batch_refine(db,'test','digest',10,30); self.assertEqual(call.call_count,3)
            self.assertEqual(db.execute("SELECT count(*) FROM llm WHERE status='error'").fetchone()[0],3); db.close()

if __name__=='__main__': unittest.main()
