"""Fictional multi-position profiles; no private player data."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import pandas as pd
from src.scoutiq_season_reports import season_export_plan
from src.scoutiq_reports import season_player_report
from src.scoutiq_nine_role_app_support import profile_key
from src.scoutiq_nine_role_similarity import RKEY
from test_scoutiq_reports import profile, metrics, TOTALS
from src.scoutiq_written_reports import WrittenAssessment, SECTIONS, ReportUnavailable


class SeasonReportsTests(unittest.TestCase):
    def setUp(self):
        self.a=profile(role='Central midfielder',minutes=1200)
        self.b=profile(role='Attacking midfielder',minutes=627)
        self.c=profile(role='Winger',minutes=60)
        self.other=profile(role='Striker',season='2425',minutes=800)
        self.other_comp=profile(role='Striker',minutes=800); self.other_comp['comp']='eng'
        self.profiles=pd.DataFrame([self.a,self.b,self.other,self.other_comp])
        self.raw=pd.DataFrame([self.a,self.b,self.c,self.other,self.other_comp]).set_index(RKEY)
        self.usage=pd.DataFrame({'Position':['Central midfielder','Attacking midfielder','Winger','Unclassified substitute'],'Minutes':[1200,627,60,50],'Share (%)':[61.9,32.4,3.1,2.6]})
    def plan(self,mins=1,usage=True):
        return season_export_plan(self.a,self.profiles,self.raw,self.usage if usage else None,mins)
    def details(self,plan):
        rows={profile_key(q):q for q in (self.a,self.b,self.c)}
        return {p['key']:dict(row=rows[p['key']],totals=TOTALS,metrics=metrics(),ready=p['role']=='Central midfielder') for p in plan if p['status']=='Included'}
    def test_exact_competition_season_all_mapped_roles(self):
        p=self.plan(); self.assertEqual([x['role'] for x in p if x['status']=='Included'],['Central midfielder','Attacking midfielder','Winger']);self.assertIsNone(p[-1]['key']);self.assertTrue(p[-1]['status'].startswith('Unclassified'))
    def test_thresholds_preserve_omitted_roles(self):
        for mins,count in [(1,3),(180,2),(450,2),(900,1)]:
            p=self.plan(mins);self.assertEqual(len(p),4);self.assertEqual(sum(x['status']=='Included' for x in p),count)
    def test_missing_source_and_minutes_mismatch(self):
        self.usage.loc[len(self.usage)]=['Full-back',10,.5]; self.assertEqual(self.plan()[-1]['status'],'Detailed statistics unavailable')
        self.usage.loc[0,'Minutes']=1100
        with self.assertRaises(ValueError):self.plan()
    def test_missing_usage(self):
        self.assertEqual(len(self.plan(usage=False)),3)
    def test_missing_raw_and_invalid_threshold(self):
        with self.assertRaises(ValueError):season_export_plan(self.a,self.profiles,None,self.usage)
        with self.assertRaises(ValueError):self.plan(100)
    def test_pdf_all_roles_and_written_identity(self):
        plan=self.plan(); details=self.details(plan)
        for k,d in details.items():
            draft={section:'Fictional '+label+' for '+k[3] for section,label in SECTIONS}
            d['assessment']=WrittenAssessment(k,float(d['row']['minutes']),'Established',draft,(),(),hashlib.sha256(repr(k).encode()).hexdigest())
        data=season_player_report(self.a,plan,details,notes='Fictional season notes')
        self.assertTrue(data.startswith(b'%PDF-'));self.assertIn(b'%%EOF',data[-30:])
        details[profile_key(self.c)]['assessment']=details[profile_key(self.a)]['assessment']
        with self.assertRaises(ReportUnavailable):season_player_report(self.a,plan,details)
    def test_reject_missing_or_wrong_detail(self):
        plan=self.plan(); details=self.details(plan);del details[profile_key(self.c)]
        with self.assertRaises(ValueError):season_player_report(self.a,plan,details)
        details=self.details(plan);details[profile_key(self.a)]['row']=self.other
        with self.assertRaises(ValueError):season_player_report(self.a,plan,details)
    def test_filtered_pdf_and_missing_assessment(self):
        p=self.plan(900);d=self.details(p);d[profile_key(self.a)]['written_unavailable']=True
        self.assertTrue(season_player_report(self.a,p,d,min_minutes=900).startswith(b'%PDF-'))

if __name__=='__main__':unittest.main()
