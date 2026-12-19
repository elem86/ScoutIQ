import unittest
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine, SearchFilters
from src.scoutiq_similarity_weights import weighted_search, normalized_weights
import test_scoutiq_nine_role_similarity as fixture


class SimilarityWeightTests(unittest.TestCase):
    def setUp(self):
        original = fixture.NineRoleEngineTests.small_engine()
        index = original._index.copy()
        # Reference (0,0); candidate 2 latest (0.1,3); candidate 3 (1,0.1).
        for pid, season, a, b in [(2,'2526',.1,3.),(3,'2526',1.,.1)]:
            index.loc[index.player_id.eq(pid)&index.season.eq(season),['z__a','z__b']] = [a,b]
        self.engine = NineRoleSimilarityEngine(index, original._registry)
        self.key = ('eng','2425',1,'Winger')
        self.cfg = SearchFilters(season_min=2024,season_max=2025,top_k=10)

    def search(self,a,b,cfg=None):
        return weighted_search(self.engine,*self.key,cfg or self.cfg,weights={'z__a':a,'z__b':b})

    def test_equal_exact_default(self):
        default = self.engine.search(*self.key,self.cfg)
        for a in [1,5,10]:
            r=self.search(a,a)
            assert_frame_equal(r.recommendations,default.recommendations)
            assert_frame_equal(r.explanations[default.explanations.columns],default.explanations)
            self.assertEqual(r.eligible_count,default.eligible_count)

    def test_weight_changes_rank_entire_pool(self):
        cfg=SearchFilters(season_min=2024,season_max=2025,top_k=1)
        self.assertEqual(self.engine.search(*self.key,cfg).recommendations.player_id.tolist(),[3])
        self.assertEqual(self.search(10,0,cfg).recommendations.player_id.tolist(),[2])
        self.assertEqual(self.search(0,10,cfg).recommendations.player_id.tolist(),[3])

    def test_weighted_distance_and_contributions(self):
        r=self.search(3,1)
        for _,hit in r.recommendations.iterrows():
            d=(hit[['z__a','z__b']].to_numpy(float))**2*np.array([.75,.25])
            self.assertAlmostEqual(hit.distance,np.sqrt(d.sum()))
            e=r.explanations.loc[r.explanations['rank'].eq(hit['rank'])]
            np.testing.assert_allclose(e.weighted_squared_gap,d)
            np.testing.assert_allclose(e.distance_contribution,d/d.sum())
            self.assertAlmostEqual(e.normalized_weight.sum(),1.)

    def test_zero_ignores_feature_and_gap_summary(self):
        r=self.search(1,0)
        self.assertTrue((r.explanations.loc[r.explanations.feature.eq('b'),'distance_contribution']==0).all())
        self.assertTrue(r.recommendations.largest_gaps.eq('a').all())
        self.assertTrue(r.recommendations.closest_features.eq('a').all())

    def test_scale_and_order_invariance(self):
        a=self.search(2,1)
        b=weighted_search(self.engine,*self.key,self.cfg,weights={'z__b':5,'z__a':10})
        assert_frame_equal(a.recommendations,b.recommendations)
        assert_frame_equal(a.explanations,b.explanations)

    def test_filters_and_latest_eligible(self):
        cfg=SearchFilters(season_min=2024,season_max=2025,max_age=22)
        r=self.search(1,0,cfg)
        self.assertEqual(r.recommendations.player_id.tolist(),[2])
        self.assertEqual(r.recommendations.season.tolist(),['2425'])
        self.assertEqual(r.eligible_count,1)
        r=self.search(1,0)
        self.assertEqual(set(r.recommendations.player_id),{2,3})
        self.assertEqual(r.recommendations.loc[r.recommendations.player_id.eq(2),'season'].item(),'2526')
        self.assertTrue(r.recommendations.primary_position.eq('Winger').all())

    def test_empty_pool(self):
        r=self.search(1,0,SearchFilters(season_min=2024,season_max=2025,leagues=('ita',)))
        self.assertEqual(r.eligible_count,0)
        self.assertTrue(r.recommendations.empty)
        self.assertTrue(r.explanations.empty)
        self.assertIn('normalized_weight',r.explanations)

    def test_zero_distance_and_stable_tie(self):
        idx=self.engine._index.copy()
        idx.loc[idx.player_id.isin([2,3]),'z__a']=0.
        self.engine=NineRoleSimilarityEngine(idx,self.engine._registry)
        r=self.search(1,0)
        self.assertEqual(r.recommendations.player_id.tolist(),[2,3])
        self.assertTrue(r.recommendations.distance.eq(0).all())
        self.assertTrue(r.explanations.distance_contribution.eq(0).all())

    def test_invalid_weights(self):
        for w in [{}, {'z__a':1},{'z__a':1,'z__b':1,'z__c':1}, {'z__a':0,'z__b':0},
                  {'z__a':-1,'z__b':1},{'z__a':True,'z__b':1},{'z__a':'1','z__b':1},
                  {'z__a':np.nan,'z__b':1},{'z__a':np.inf,'z__b':1}]:
            with self.subTest(w=w),self.assertRaises(ValueError):
                weighted_search(self.engine,*self.key,self.cfg,weights=w)

    def test_default_not_mutated(self):
        before=self.engine.search(*self.key,self.cfg)
        index=self.engine._index.copy(deep=True)
        self.search(10,0)
        after=self.engine.search(*self.key,self.cfg)
        assert_frame_equal(before.recommendations,after.recommendations)
        assert_frame_equal(before.explanations,after.explanations)
        assert_frame_equal(index,self.engine._index)

    def test_normalization_large_values(self):
        np.testing.assert_allclose(normalized_weights(['a','b'],{'a':1e308,'b':1e308}),[.5,.5])

    def test_exact_role_reference(self):
        with self.assertRaises(KeyError):
            weighted_search(self.engine,'eng','2425',1,'Striker',self.cfg,weights={'z__a':1,'z__b':0})
