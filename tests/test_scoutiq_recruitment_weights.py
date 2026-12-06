import unittest
import numpy as np
import pandas as pd
from src.scoutiq_recruitment_weights import Preference, score_preferences
from src.scoutiq_criteria_search import Criterion
from src.scoutiq_weighted_search import search_profiles
from src.scoutiq_nine_role_similarity import ROLE,RKEY

class WeightedSearchTests(unittest.TestCase):
    def setUp(self):
        rows=[dict(comp='eng' if i%2 else 'ita',season='2526',player_id=i,**{ROLE:'Central midfielder'},minutes=900,progressive_passes=i*10,ball_recoveries=(21-i)*10,dispossessed=i,age_accepted=22) for i in range(1,21)]
        rows.append(dict(rows[-1],player_id=21,ball_recoveries=np.nan,minutes=500))
        self.meta=pd.DataFrame(rows); self.raw=self.meta.set_index(RKEY)
    def search(self,**kw):
        args=dict(role='Central midfielder',season='2526',metric='progressive_passes_p90',min_minutes=1,top_k=100)
        args.update(kw); return search_profiles(self.raw,self.meta,**args)
    def test_weighted_formula(self):
        f=pd.DataFrame({'pct__a':[90,50],'pct__b':[20,80]})
        s=score_preferences(f,[Preference('a',weight=3),Preference('b',weight=1)])
        np.testing.assert_allclose(s.weighted_fit,[72.5,57.5])
        np.testing.assert_allclose(s['contribution__a']+s['contribution__b'],s.weighted_fit)
    def test_lower_direction(self):
        f=pd.DataFrame({'pct__a':[10,90]}); s=score_preferences(f,[Preference('a','lowest')]); np.testing.assert_allclose(s.weighted_fit,[90,10])
    def test_target_range(self):
        f=pd.DataFrame({'pct__a':[0,30,40,50,60,70,100]}); s=score_preferences(f,[Preference('a','target',1,40,60)]); np.testing.assert_allclose(s.weighted_fit,[60,90,100,100,100,90,60])
    def test_invalid_settings(self):
        for args in [('a','highest',0),('a','highest',float('nan')),('a','bad',1),('a','target',1,70,20)]:
            with self.assertRaises(ValueError): Preference(*args)
        with self.assertRaises(ValueError): score_preferences(pd.DataFrame({'pct__a':[10]}),[Preference('a'),Preference('a')])
    def test_priority_reverses_ranking(self):
        p,_=self.search(preferences=[Preference('progressive_passes_p90',weight=9),Preference('ball_recoveries_p90',weight=1)])
        q,_=self.search(preferences=[Preference('progressive_passes_p90',weight=1),Preference('ball_recoveries_p90',weight=9)])
        self.assertEqual(p.player_id.iloc[0],20); self.assertEqual(q.player_id.iloc[0],1)
    def test_missing_not_zero_or_renormalized(self):
        p,a=self.search(preferences=[Preference('progressive_passes_p90'),Preference('ball_recoveries_p90')]); self.assertNotIn(21,p.player_id.tolist()); self.assertEqual(a['missing_weighted'],1)
        f=pd.DataFrame({'pct__a':[80,80,80],'pct__b':[np.nan,np.inf,-1]}); self.assertTrue(score_preferences(f,[Preference('a'),Preference('b')]).weighted_fit.isna().all())
    def test_hard_filters(self):
        p,_=self.search(criteria=[Criterion('progressive_passes_p90','highest',20)],preferences=[Preference('ball_recoveries_p90')]); self.assertEqual(p.player_id.tolist(),[17,18,19,20])
    def test_benchmark_and_extra_display_independence(self):
        pref=[Preference('progressive_passes_p90')]; p,a=self.search(preferences=pref,metric='xa_p90',leagues=['ita']); q,b=self.search(preferences=pref)
        self.assertFalse(p.empty); self.assertTrue(p['xa_p90'].isna().all()); self.assertEqual(a['peer_counts']['progressive_passes_p90'],b['peer_counts']['progressive_passes_p90']); np.testing.assert_allclose(p.weighted_fit,q.set_index('player_id').loc[p.player_id,'weighted_fit'])
    def test_insufficient_peers(self):
        p,a=self.search(preferences=[Preference('progressive_passes_p90')],min_peers=30); self.assertTrue(p.empty); self.assertEqual(a['missing_weighted'],21)
    def test_dedup_after_scoring(self):
        self.meta=pd.concat([self.meta,pd.DataFrame([dict(self.meta.iloc[0],comp='ita',progressive_passes=10000)])],ignore_index=True); self.raw=self.meta.set_index(RKEY)
        p,_=self.search(preferences=[Preference('progressive_passes_p90')]); self.assertTrue(p.player_id.is_unique); self.assertEqual(p.iloc[0].comp,'ita'); self.assertEqual(p.iloc[0].player_id,1)
    def test_no_mutation_and_default_unchanged(self):
        old=self.raw.copy(deep=True); before,_=self.search(); self.search(preferences=[Preference('ball_recoveries_p90')]); after,_=self.search(); pd.testing.assert_frame_equal(before,after);pd.testing.assert_frame_equal(old,self.raw)
    def test_invalid_metric_or_conflicting_mode(self):
        with self.assertRaises(ValueError): self.search(preferences=[Preference('unknown')])
        with self.assertRaises(ValueError): self.search(preferences=[Preference('saves_p90')])
        with self.assertRaises(ValueError): self.search(preferences=[Preference('progressive_passes_p90')],rank_by_fit=True)

if __name__=='__main__': unittest.main()
