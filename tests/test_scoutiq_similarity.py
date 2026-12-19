"""Synthetic tests; no real player data required. Run from repository root."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from src.scoutiq_similarity import (SimilarityEngine, SearchFilters, distances,
                                    self_rank, overlap, verify_fingerprints, sha256)


def fixture():
    # 1=self (two seasons), 2=transfer, 3=ended, 4=uncertain age,
    # 5=emerging, 6=unknown age, 7=wrong role, 8=invalid bounds.
    rows = [
        (1,'eng',2024,1000,22,22,22,0,0,False,'Test'),
        (1,'eng',2025,1000,23,23,23,0,0,False,'Test'),
        (2,'eng',2024,2000,20,20,20,0,0,False,'Test'),
        (2,'ita',2025,1200,21,21,21,.2,.4,False,'Test'),
        (2,'eng',2025,1100,21,21,21,.01,.01,False,'Test'),
        (3,'eng',2025,1200,20,20,20,.01,.01,True,'Test'),
        (4,'eng',2025,1800,np.nan,21,23,.1,.1,False,'Test'),
        (5,'ita',2025,800,19,19,19,.1,.1,False,'Test'),
        (6,'eng',2025,1000,np.nan,np.nan,np.nan,.3,.3,False,'Test'),
        (7,'eng',2025,1000,20,20,20,0,0,False,'Other'),
        (8,'eng',2025,1000,np.nan,23,21,.4,.4,False,'Test'),
    ]
    p = pd.DataFrame(rows, columns=['player_id','comp','season_start','minutes',
        'age_accepted','age_estimated_lower','age_estimated_upper','z__x','z__y',
        'recruitment_excluded','primary_position'])
    p['season'] = p.season_start.map({2024:'2425',2025:'2526'})
    p['player'] = 'Synthetic ' + p.player_id.astype(str)
    p['profile_last_team'] = 'Synthetic club'
    p['cluster_id'] = p.player_id.eq(2).astype(int)
    p['archetype'] = 'Synthetic role'
    p['assignment_warning'] = 'none'
    p['role_shift_warning'] = False
    p['career_status'] = 'unknown'
    p['birth_date_status'] = 'synthetic'
    p['age_candidate'] = 18  # provisional dates must not affect eligibility
    p['split'] = 'holdout'
    registry = pd.DataFrame([(r,c,.5) for r in ['Test','Other'] for c in ['z__x','z__y']],
                            columns=['primary_position','matrix_column','weight'])
    return p, registry


class SimilarityTests(unittest.TestCase):
    def setUp(self):
        self.index, self.registry = fixture()
        self.engine = SimilarityEngine(self.index, self.registry)

    def search(self, **kwargs):
        return self.engine.search('eng','2425',1,SearchFilters(**kwargs))

    def ids(self, **kwargs):
        return self.search(**kwargs).recommendations.player_id.tolist()

    def test_default(self):
        r = self.search()
        self.assertEqual(r.recommendations.player_id.tolist(), [4,6,2,8])
        self.assertEqual(r.eligible_count, 4)
        self.assertTrue(r.fewer_than_requested)
        self.assertEqual(r.recommendations['rank'].tolist(), [1,2,3,4])
        self.assertFalse(bool(r.recommendations.loc[r.recommendations.player_id.eq(2),'same_archetype'].iloc[0]))

    def test_age(self):
        self.assertEqual(self.ids(max_age=22), [2])
        self.assertEqual(self.ids(max_age=22,allow_uncertain=True), [4,2])

    def test_leagues_filter_before_deduplication(self):
        self.assertEqual(self.ids(leagues=['eng']), [2,4,6,8])
        self.assertEqual(self.ids(leagues=['ita']), [2])
        self.assertEqual(self.ids(leagues=[]), [])

    def test_minutes(self):
        self.assertIn(5,self.ids(min_minutes=450))
        self.assertEqual(self.ids(min_minutes=1800), [4])

    def test_seasons(self):
        self.assertEqual(self.ids(season_min=2024,season_max=2024), [2])
        r = self.search(season_min=2024)
        self.assertEqual(r.recommendations.loc[r.recommendations.player_id.eq(2),'comp'].iloc[0],'ita')

    def test_exclusion(self):
        self.assertIn(3,self.ids(exclude_ended=False))
        self.assertNotIn(1,self.ids(exclude_ended=False))
        self.assertNotIn(7,self.ids(exclude_ended=False))

    def test_distances(self):
        q = self.engine.reference('eng','2425',1)
        p = self.index.loc[self.index.player_id.eq(2)&self.index.comp.eq('ita')]
        self.assertAlmostEqual(distances(q,p,['z__x','z__y'])[0],np.sqrt(.1))
        self.assertAlmostEqual(distances(q,p,['z__x','z__y'],'mae')[0],.3)
        self.assertEqual(self_rank(np.array([.1,.1,.3]),0,1),(1.5,False))
        self.assertAlmostEqual(overlap([1,2],[2,3]),1/3)

    def test_explanations(self):
        r = self.search()
        self.assertTrue(np.allclose(r.explanations.groupby('rank').distance_contribution.sum(),1))
        self.assertEqual(r.recommendations.loc[r.recommendations.player_id.eq(2),'largest_gaps'].iloc[0],'y; x')
        self.assertIn('reference_assignment_warning',r.recommendations)
        exact = self.search(season_min=2024,season_max=2024)
        self.assertEqual(exact.explanations.distance_contribution.sum(),0)

    def test_empty(self):
        r = self.search(leagues=['not_a_league'])
        self.assertEqual(r.eligible_count,0)
        self.assertTrue(r.recommendations.empty and r.explanations.empty)
        self.assertIn('distance_contribution',r.explanations)

    def test_tie_order_and_top_k(self):
        r = self.search(min_minutes=450,top_k=1)
        self.assertEqual(r.recommendations.player_id.tolist(),[4])
        self.assertEqual(r.eligible_count,5)
        self.assertFalse(r.fewer_than_requested)

    def test_invalid_filters(self):
        for kw in [{'min_minutes':449},{'season_min':2026},{'top_k':0},
                   {'top_k':1.5},{'max_age':np.nan},{'leagues':'eng'}]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                SearchFilters(**kw)

    def test_schema_and_lookup(self):
        with self.assertRaises(KeyError): self.engine.reference('none','2526',1)
        with self.assertRaises(ValueError): SimilarityEngine(pd.concat([self.index,self.index]),self.registry)
        bad = self.registry.copy(); bad.loc[0,'weight'] = .8
        with self.assertRaises(ValueError): SimilarityEngine(self.index,bad)
        self.assertEqual(len(self.engine.profiles('sYNTHETIC 1')),2)
        self.assertFalse(any(c.startswith('z__') for c in self.engine.profiles()))

    def test_read_only(self):
        copy = self.engine.role_table('Test'); copy['minutes'] = 0
        self.assertEqual(self.search().eligible_count,4)
        r = self.search(); r.recommendations['minutes'] = 0
        self.assertGreater(self.search().recommendations.minutes.min(),0)

    def test_fingerprints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); p = root/'example.txt'; p.write_text('before')
            manifest = root/'manifest.csv'
            pd.DataFrame([{'file':'example.txt','sha256':sha256(p)}]).to_csv(manifest,index=False)
            self.assertEqual(verify_fingerprints(root,manifest,['example.txt']),1)
            p.write_text('after')
            with self.assertRaises(ValueError): verify_fingerprints(root,manifest)


if __name__ == '__main__':
    unittest.main()
