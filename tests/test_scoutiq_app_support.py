"""UI presentation tests with the existing synthetic similarity fixture."""
import unittest
from test_scoutiq_similarity import fixture
from src.scoutiq_similarity import SimilarityEngine
from src.scoutiq_app_support import (age_label, season_label, profile_key, profile_label,
                                    discover, compare_profiles, display_table)

class AppSupportTests(unittest.TestCase):
    def setUp(self):
        index, registry = fixture()
        self.engine = SimilarityEngine(index, registry)
        self.p = self.engine.profiles()

    def test_explorer(self):
        p = discover(self.p, 'synthetic 2', seasons=[2025], leagues=['ita'])
        self.assertEqual(len(p), 1)
        self.assertEqual(profile_key(p.iloc[0]), ('ita','2526',2))
        self.assertIn('2025/26', profile_label(p.iloc[0]))
        self.assertTrue(discover(self.p, '[').empty)  # literal matching
        self.assertEqual(len(discover(self.p, 'Synthetic 2')), 3)  # no deduplication

    def test_age(self):
        self.assertEqual(age_label(self.engine.reference('eng','2526',4)), '21–23 (estimated)')
        self.assertEqual(age_label(self.engine.reference('eng','2526',8)), 'Unknown')
        self.assertEqual(age_label(self.engine.reference('eng','2526',1)), '23 (accepted)')
        self.assertEqual(season_label(2025),'2025/26')

    def test_comparison(self):
        table, rms = compare_profiles(self.engine, ('eng','2425',1), ('ita','2526',2))
        self.assertAlmostEqual(rms, .1**.5)
        self.assertEqual(table.Feature.tolist(), ['x','y'])
        with self.assertRaises(ValueError):
            compare_profiles(self.engine, ('eng','2425',1), ('eng','2526',7))

    def test_table(self):
        result = self.engine.search('eng','2425',1)
        out = display_table(result.recommendations)
        self.assertEqual(len(out), result.returned_count)
        self.assertIn('RMS distance', out)
        self.assertIn('Assignment warning', out)
        self.assertFalse(any(c.startswith('z__') for c in out))
        self.assertTrue(display_table(result.recommendations.head(0)).empty)

if __name__ == '__main__': unittest.main()
