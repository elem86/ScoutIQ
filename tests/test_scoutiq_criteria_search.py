import unittest
import numpy as np
import pandas as pd
from src.scoutiq_criteria_search import Criterion, midrank, metric_values, search_profiles, available_metrics
from src.scoutiq_nine_role_similarity import ROLE, RKEY

class CriteriaSearchTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for i in range(1,21):
            rows.append(dict(comp='eng' if i%2 else 'ita',season='2526',player_id=i,**{ROLE:'Central midfielder'},minutes=900,progressive_passes=i*10,ball_recoveries=(21-i)*10,passes=100,passes_completed=90,age_accepted=20+i%10,recruitment_excluded=False))
        rows.extend([dict(rows[-1],player_id=21,minutes=400,progressive_passes=200,ball_recoveries=100,age_accepted=21),dict(rows[-1],player_id=22,minutes=627,progressive_passes=300,ball_recoveries=np.nan,age_accepted=22),dict(rows[-1],player_id=23,**{ROLE:'Winger'},progressive_passes=99999),dict(rows[-1],player_id=24,season='2425',progressive_passes=99999)])
        self.profiles=pd.DataFrame(rows)
        self.raw=self.profiles.set_index(RKEY)
    def search(self,**kw):
        defaults=dict(role='Central midfielder',season='2526',metric='progressive_passes_p90',min_minutes=1,top_k=100)
        defaults.update(kw)
        return search_profiles(self.raw,self.profiles,**defaults)
    def test_leaderboard_all_minutes_and_role_scope(self):
        p,a=self.search(top_k=10)
        self.assertEqual(len(p),10)
        self.assertEqual(p.player_id.iloc[0],21)
        self.assertIn(21,p.player_id.tolist())
        self.assertIn(22,p.player_id.tolist())
        self.assertEqual(a['benchmark_profiles'],20)
        self.assertNotIn(23,p.player_id.tolist())
    def test_lower_numeric_leaderboard(self):
        p,_=self.search(direction='lowest',top_k=1)
        self.assertEqual(p.player_id.tolist(),[1])
    def test_and_missing_excluded(self):
        p,_=self.search(criteria=[Criterion('progressive_passes_p90','highest',20),Criterion('ball_recoveries_p90','highest',20)])
        self.assertEqual(p.player_id.tolist(),[21])
    def test_bottom_percentile(self):
        p,_=self.search(criteria=[Criterion('progressive_passes_p90','lowest',10)])
        self.assertEqual(p.player_id.tolist(),[2,1])
    def test_benchmark_independent_of_candidate_filters(self):
        p,a=self.search(leagues=['ita'],max_age=23,min_minutes=450)
        q,b=self.search()
        self.assertEqual(a['peer_counts'],b['peer_counts'])
        self.assertTrue(p.comp.eq('ita').all())
        self.assertTrue(p.age_accepted.le(23).all())
        self.assertTrue(p.minutes.ge(450).all())
        pd.testing.assert_series_equal(p.set_index('player_id')['pct__progressive_passes_p90'].sort_index(),q.set_index('player_id').loc[p.player_id,'pct__progressive_passes_p90'].sort_index())
    def test_midrank_ties_and_small_sample(self):
        x=pd.Series([0.,1.,2.,np.nan,3.]); p=pd.Series([1.]*10+[2.]*10)
        got,n=midrank(x,p); np.testing.assert_allclose(got,[0,25,75,np.nan,100]); self.assertEqual(n,20)
        self.assertTrue(midrank(x,p[:9])[0].isna().all())
    def test_merged_winger_rates_and_attempt_rules(self):
        f=pd.DataFrame(dict(minutes=[550,180,400],passes=[30,19,25],passes_completed=[24,19,26],goals=[1,0,np.nan],assists=[2,1,0],progressive_passes=[11,4,20]))
        np.testing.assert_allclose(metric_values(f,'pass_accuracy_pct_benchmark'),[80,np.nan,np.nan])
        np.testing.assert_allclose(metric_values(f,'goal_assists_p90'),[270/550,0.5,np.nan])
        np.testing.assert_allclose(metric_values(f,'progressive_passes_p90'),[990/550,2,4.5])
    def test_duplicate_player_ranked_then_deduplicated(self):
        dup=dict(self.profiles.iloc[0],comp='ita',progressive_passes=3000)
        self.profiles=pd.concat([self.profiles,pd.DataFrame([dup])],ignore_index=True); self.raw=self.profiles.set_index(RKEY)
        p,_=self.search(); self.assertTrue(p.player_id.is_unique); self.assertEqual(p.iloc[0].comp,'ita')
        p,_=self.search(distinct_players=False); self.assertEqual(p.player_id.eq(1).sum(),2)
    def test_fit_rank_and_inverted_direction(self):
        p,_=self.search(criteria=[Criterion('progressive_passes_p90','highest',100),Criterion('ball_recoveries_p90','lowest',100)],rank_by_fit=True)
        self.assertTrue(p.criteria_fit.is_monotonic_decreasing)
        self.assertNotIn(22,p.player_id.tolist())
        np.testing.assert_allclose(p.criteria_fit,(p['pct__progressive_passes_p90']+100-p['pct__ball_recoveries_p90'])/2)
    def test_unavailable_and_goalkeeper_metric(self):
        self.assertNotIn('saves_p90',available_metrics(self.raw,'Central midfielder','2526'))
        p,_=self.search(metric='xa_p90'); self.assertTrue(p.empty)
    def test_no_peers_no_percentile_filter(self):
        p,_=self.search(criteria=[Criterion('progressive_passes_p90','highest',100)],min_peers=100)
        self.assertTrue(p.empty)
        p,_=self.search(min_peers=100); self.assertFalse(p.empty)
        self.assertTrue(p['pct__progressive_passes_p90'].isna().all())
    def test_no_mutation(self):
        raw=self.raw.copy(deep=True); profiles=self.profiles.copy(deep=True); self.search()
        pd.testing.assert_frame_equal(raw,self.raw); pd.testing.assert_frame_equal(profiles,self.profiles)

if __name__=='__main__': unittest.main()
