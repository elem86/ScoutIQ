import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.scoutiq_report_batch import open_store,SECTIONS,dump
from src.scoutiq_report_refinement import qualitative_context,refine,validate_qualitative,resume_refinement

class RefinementTests(unittest.TestCase):
    def record(self):
        return dict(key=['ITA','2526',42,'Central midfielder'],player='Private name',team='Private club',minutes=90,sample='Very limited',evidence=[
            dict(metric='dispossessed_p90',label='Dispossessions / 90',percentile=98,value=5,peers=200,direction='lower'),
            dict(metric='xa_p90',label='xA / 90',percentile=None,value=None,peers=0,direction='higher'),
            dict(metric='progressive_passes_p90',label='Progressive passes / 90',percentile=90,value=8,peers=200,direction='higher')])
    def test_context(self):
        c=qualitative_context(self.record()); s=dump(c)
        self.assertNotRegex(s,r'\d'); self.assertNotIn('Private',s)
        self.assertEqual(len(c['statistics']),2)
        self.assertEqual(c['statistics'][0]['interpretation'],'unfavorable extreme')
        self.assertTrue(c['limited_exposure'])
    def test_validation(self):
        valid={k:'Review available evidence.' for k in SECTIONS}
        self.assertEqual(validate_qualitative(valid),valid)
        for v in ('','95 percentile','x'*1601):
            with self.assertRaisesRegex(ValueError,'overview:'):
                validate_qualitative(dict(valid,overview=v))
    def test_request(self):
        valid={k:'Review available evidence.' for k in SECTIONS}
        with patch('src.scoutiq_report_refinement.local_request',return_value={'message':{'content':dump(valid)}}) as call:
            self.assertEqual(refine(self.record(),'test',30),valid)
            self.assertNotRegex(call.call_args.args[1]['messages'][1]['content'],r'\d')
    def test_resume_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=open_store(Path(tmp)/'reports.sqlite','old-signature')
            r=self.record(); k=dump(r['key']); valid={s:'Review available evidence.' for s in SECTIONS}
            with db:
                db.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(k,r['key'][3],r['sample'],dump(r),'original draft'))
                db.execute('INSERT INTO llm VALUES(?,?,?,?,?,?,?)',(k,'test','digest','error',None,'old error',1))
            with patch('src.scoutiq_report_refinement.refine',return_value=valid) as call:
                resume_refinement(db,'test','digest',1,30)
                resume_refinement(db,'test','digest',1,30)
                self.assertEqual(call.call_count,1)
            self.assertEqual(db.execute('SELECT draft FROM reports').fetchone()[0],'original draft')
            self.assertEqual(db.execute('SELECT status FROM llm').fetchone()[0],'needs_review')
            db.close(); open_store(Path(tmp)/'reports.sqlite','old-signature').close()
    def test_truncated(self):
        with patch('src.scoutiq_report_refinement.local_request',return_value={'done_reason':'length'}):
            with self.assertRaisesRegex(ValueError,'truncated'):
                refine(self.record(),'test',30)

if __name__=='__main__': unittest.main()
