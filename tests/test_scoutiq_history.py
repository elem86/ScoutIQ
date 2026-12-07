import unittest
import numpy as np
import pandas as pd
from src.scoutiq_history import career_evidence, historical_metrics, compare_periods, trend_figure, UNCLASSIFIED
from src.scoutiq_nine_role_similarity import RKEY, ROLE

R='Central midfielder'; W='Winger'; M='goals_p90'; A='pass_accuracy_pct_benchmark'

def row(pid,season,comp,role,minutes,**kw):
    return dict(player_id=pid,season=season,comp=comp,**{ROLE:role},minutes=minutes,**kw)

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.p=pd.DataFrame([
            row(1,'2223','ita',R,900,profile_last_team='Club A',age_accepted=20,archetype='Style A',ml_ready=True),
            row(1,'2223','ita',W,300,profile_last_team='Club A',age_accepted=20,archetype='Not assigned',ml_ready=False),
            row(1,'2425','ita',R,450,profile_last_team='Club B',age_estimated_lower=21,age_estimated_upper=23,archetype='Style B',ml_ready=True),
            row(1,'2425','eng',R,900,profile_last_team='Club C',age_estimated_lower=21,age_estimated_upper=23,archetype='Style A',ml_ready=True),
            row(2,'2223','ita',R,900,profile_last_team='Other player')])
        self.u=pd.DataFrame([row(1,'2223','ita',R,900),row(1,'2223','ita',W,100),row(1,'2223','ita','Wide midfielder',200),row(1,'2223','ita','__UNMAPPED__',90),row(1,'2324','ita','__UNMAPPED__',30),row(1,'2425','ita',R,450),row(1,'2425','eng',R,900),row(2,'2223','ita',R,900)])
        records=[row(1,'2223','ita',R,900,goals=2,passes=100,passes_completed=80),row(1,'2425','ita',R,450,goals=3,passes=10,passes_completed=9),row(1,'2425','eng',R,900,goals=np.nan,passes=50,passes_completed=40),row(1,'2223','ita',W,300,goals=100)]
        for s in ['2223','2425']:
            for i in range(10,20): records.append(row(i,s,'eng' if i%2 else 'ita',R,900,goals=i-10,passes=100,passes_completed=70))
            records.append(row(30,s,'ita',R,10,goals=100))
            records.append(row(31,s,'ita',W,900,goals=100))
        self.raw=pd.DataFrame(records).set_index(RKEY)
    def test_usage_consolidation_and_unknown_only_season(self):
        t,u,p=career_evidence(self.p,self.u,1)
        self.assertEqual(t.minutes.sum(),2670); self.assertEqual(t.unclassified_minutes.sum(),120)
        self.assertEqual(t.season.tolist(),['2223','2324','2425','2425'])
        self.assertEqual(t.loc[t.season.eq('2324'),'dominant_role'].item(),'Unclassified only')
        self.assertEqual(u.loc[u[ROLE].eq(W),'minutes'].item(),300)
        self.assertTrue(np.allclose(u.groupby(['comp','season']).share_pct.sum(),100))
        self.assertEqual(len(p),4); self.assertEqual(p.loc[p[ROLE].eq(W),'archetype'].item(),'Not assigned')
    def test_same_season_competitions_separate(self):
        t,_,_=career_evidence(self.p,self.u,1); q=t.loc[t.season.eq('2425')]
        self.assertEqual(q.minutes.tolist(),[900,450]); self.assertEqual(q.last_role_clubs.tolist(),['Club C','Club B'])
        self.assertEqual(q.age.tolist(),['21–23 (estimated)']*2)
    def test_missing_catalogue_role_keeps_minutes(self):
        t,_,_=career_evidence(self.p.loc[self.p[ROLE].ne(W)],self.u,1)
        self.assertEqual(t.catalogue_missing_roles.sum(),1); self.assertEqual(t.minutes.sum(),2670)
    def test_disagreement_and_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,'disagree'): career_evidence(self.p,self.u.assign(minutes=self.u.minutes+1),1)
        with self.assertRaisesRegex(ValueError,'Duplicate'): career_evidence(self.p,pd.concat([self.u,self.u]),1)
        with self.assertRaisesRegex(ValueError,'Duplicate'): career_evidence(pd.concat([self.p,self.p]),self.u,1)
    def test_no_mutation(self):
        p=self.p.copy(deep=True); u=self.u.copy(deep=True); raw=self.raw.copy(deep=True)
        career_evidence(self.p,self.u,1); historical_metrics(self.raw,1,R,[M,A]); pd.testing.assert_frame_equal(p,self.p); pd.testing.assert_frame_equal(u,self.u); pd.testing.assert_frame_equal(raw,self.raw)
    def test_history_exact_role_and_benchmark(self):
        h=historical_metrics(self.raw,1,R,[M,A]); self.assertEqual(len(h),3)
        self.assertAlmostEqual(h.loc[h.season.eq('2223'),M].item(),.2)
        target=h.loc[h.comp.eq('ita')&h.season.eq('2425')].iloc[0]
        self.assertAlmostEqual(target[M],.6); self.assertEqual(target['n__'+M],10); self.assertAlmostEqual(target['pct__'+M],65)
        self.assertTrue(pd.isna(target[A])); self.assertTrue(pd.isna(target['pct__'+A]))
        self.assertTrue(pd.isna(h.loc[h.comp.eq('eng'),M].item()))
    def test_display_minutes_independent_of_benchmark(self):
        a=historical_metrics(self.raw,1,R,[M],min_minutes=1); b=historical_metrics(self.raw,1,R,[M],min_minutes=900)
        self.assertEqual(len(b),2); pd.testing.assert_frame_equal(a.loc[a.minutes.ge(900)].reset_index(drop=True),b)
    def test_insufficient_peers(self):
        h=historical_metrics(self.raw,1,R,[M],min_peers=12); self.assertTrue(h['pct__'+M].isna().all()); self.assertEqual(h['n__'+M].tolist(),[11,10,10])
    def test_comparison_exact_and_missing(self):
        h=historical_metrics(self.raw,1,R,[M,A]); earlier=('ita','2223',1,R); later=('ita','2425',1,R)
        d=compare_periods(h,earlier,later,[M,A]); self.assertAlmostEqual(d.iloc[0]['Raw change'],.4); self.assertTrue(pd.isna(d.iloc[1]['Raw change']))
        with self.assertRaises(ValueError): compare_periods(h,later,earlier,[M])
        with self.assertRaises(ValueError): compare_periods(h,earlier,('ita','2425',1,W),[M])
        with self.assertRaises(ValueError): compare_periods(h,later,('eng','2425',1,R),[M])
    def test_chart_gaps_and_separate_leagues(self):
        h=historical_metrics(self.raw,1,R,[M]); fig=trend_figure(h,M,percentile=True)
        self.assertEqual(len(fig.data),2); self.assertEqual(list(fig.data[1].x),[2022,2023,2024]); self.assertTrue(pd.isna(fig.data[1].y[1])); self.assertFalse(fig.data[1].connectgaps); self.assertEqual(tuple(fig.layout.yaxis.range),(0,100))
    def test_empty_and_invalid_metric(self):
        self.assertTrue(historical_metrics(self.raw,999,R,[M]).empty)
        with self.assertRaises(ValueError): historical_metrics(self.raw,1,R,['saves_p90'])
        with self.assertRaises(ValueError): historical_metrics(pd.concat([self.raw,self.raw]),1,R,[M])
    def test_no_usage_rejected(self):
        with self.assertRaises(ValueError): career_evidence(self.p,self.u.iloc[:0],1)

if __name__=='__main__': unittest.main()
