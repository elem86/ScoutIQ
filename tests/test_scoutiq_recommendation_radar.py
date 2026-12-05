"""Regression checks for the Similar Players overlay radar."""
import unittest
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_app_support import shared_radar_tables, radar_figure

class RecommendationRadarTests(unittest.TestCase):
    def table(self, ids, vals):
        return pd.DataFrame({'Feature ID':ids,'Feature':[x.upper() for x in ids],'Percentile':vals})

    def test_aligned_overlay_uses_both_players_and_matching_axes(self):
        left = self.table(['a','b','c','d'], [10,20,30,np.nan])
        right = self.table(['c','a','d','b'], [90,70,50,80])
        a,b=shared_radar_tables(left,right)
        self.assertEqual(a['Feature ID'].tolist(), ['a','b','c'])
        self.assertEqual(b.Percentile.tolist(),[70,80,90])
        fig=radar_figure([a,b],['Reference','Recommendation'])
        self.assertEqual([t.name for t in fig.data], ['Reference','Recommendation'])
        self.assertEqual(list(fig.data[0].theta),list(fig.data[1].theta))
        self.assertEqual(list(fig.data[1].r),[70,80,90,70])
        self.assertTrue(pd.isna(left.Percentile.iloc[-1]))

    def test_missing_nonfinite_and_invalid_axes_removed(self):
        a,b=shared_radar_tables(self.table(['a','b','c','d','e'],[0,20,30,40,50]),
                                self.table(['a','b','c','d'],[100,np.inf,np.nan,101]))
        self.assertEqual(a['Feature ID'].tolist(),['a'])
        self.assertEqual(b.Percentile.tolist(),[100])

    def test_empty_source_is_safe(self):
        a,b=shared_radar_tables(self.table([],[]),self.table(['a'],[20]))
        self.assertTrue(a.empty and b.empty)

    def test_changing_recommendation_changes_overlay(self):
        left=self.table(['a','b','c'],[25,50,75])
        a,b=shared_radar_tables(left,self.table(['a','b','c'],[10,20,30]))
        _,c=shared_radar_tables(left,self.table(['a','b','c'],[90,80,70]))
        f1=radar_figure([a,b],['Reference','First'])
        f2=radar_figure([a,c],['Reference','Second'])
        self.assertEqual(list(f1.data[0].r),list(f2.data[0].r))
        self.assertNotEqual(list(f1.data[1].r),list(f2.data[1].r))

if __name__=='__main__': unittest.main()
