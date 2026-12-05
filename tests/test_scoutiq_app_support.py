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


class V2SupportTests(unittest.TestCase):
    def setUp(self):
        index, registry = fixture()
        self.engine = SimilarityEngine(index, registry)

    def test_labels(self):
        from src.scoutiq_app_support import league_label, feature_label
        self.assertEqual(league_label('ita'), 'Serie A')
        self.assertEqual(league_label('other'), 'other')
        self.assertEqual(feature_label('z__npxg_p90'), 'Non-penalty xG / 90')
        self.assertEqual(feature_label('pass_pct_benchmark'), 'Pass (%) (benchmark)')

    def test_percentiles(self):
        from src.scoutiq_app_support import percentile_profile
        q = self.engine.reference('eng','2526',1)
        t,n = percentile_profile(self.engine,q)
        pool = self.engine.role_table(q.primary_position)
        pool = pool.loc[pool.season_start.eq(q.season_start)&pool.minutes.ge(900)]
        self.assertEqual(n,len(pool))
        self.assertEqual(t['Feature ID'].tolist(),['x','y'])
        for c,p in zip(['z__x','z__y'],t.Percentile):
            self.assertAlmostEqual(p, 100*((pool[c]<q[c]).sum()+.5*(pool[c]==q[c]).sum())/n)
        empty,n = percentile_profile(self.engine,q,min_minutes=99999)
        self.assertEqual(n,0)
        self.assertTrue(empty.Percentile.isna().all())

    def test_raw_exact_only(self):
        import pandas as pd
        from src.scoutiq_app_support import raw_values
        q = self.engine.reference('eng','2526',1)
        raw = pd.DataFrame({'comp':['eng'],'season':['2526'],'player_id':[1],'x':[7.5]}).set_index(['comp','season','player_id'])
        x,y = raw_values(raw,q,['x','y'])
        self.assertEqual(x,7.5)
        self.assertTrue(pd.isna(y))

    def test_portrait_approval(self):
        from pathlib import Path
        import tempfile
        import pandas as pd
        from src.scoutiq_app_support import portrait_for
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.assertIsNone(portrait_for(p,1))
            (p/'1.png').write_bytes(b'fixture')
            r=dict(player_id='1',file='1.png',source_url='https://example.org/photo',author='Test',license='CC BY 4.0',approved='true')
            pd.DataFrame([r]).to_csv(p/'portraits.csv',index=False)
            self.assertEqual(portrait_for(p,1)[0],p/'1.png')
            for bad in [dict(approved='false'),dict(file='../1.png'),dict(author='')]:
                pd.DataFrame([r|bad]).to_csv(p/'portraits.csv',index=False)
                self.assertIsNone(portrait_for(p,1))
            pd.DataFrame([r,r]).to_csv(p/'portraits.csv',index=False)
            self.assertIsNone(portrait_for(p,1))

class V3SupportTests(unittest.TestCase):
    def setUp(self):
        index, registry = fixture()
        self.engine = SimilarityEngine(index, registry)

    def test_comparison_names(self):
        from src.scoutiq_app_support import comparison_names
        a = self.engine.reference('eng','2425',1)
        b = self.engine.reference('ita','2526',2)
        self.assertEqual(comparison_names(a,b), [a.player,b.player])
        c = self.engine.reference('eng','2526',1)
        labels = comparison_names(a,c)
        self.assertNotEqual(*labels)
        self.assertIn('2024/25', labels[0])
        self.assertIn('2025/26', labels[1])
        d = b.copy(); d['player'] = c.player; d['comp'] = c.comp
        labels = comparison_names(c,d)
        self.assertNotEqual(*labels)
        self.assertIn('ID', labels[0])

    def test_metric_direction(self):
        from src.scoutiq_app_support import metric_direction
        for f in ['z__dispossessed_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90']:
            self.assertEqual(metric_direction(f), 'Lower usually preferable')
        self.assertEqual(metric_direction('interceptions_p90'), 'Context-dependent')

    def test_radar_figure(self):
        from src.scoutiq_app_support import radar_figure, percentile_profile, PLAYER_COLORS
        q = self.engine.reference('eng','2526',1)
        t, n = percentile_profile(self.engine,q)
        fig = radar_figure([t,t],['First','Second'])
        self.assertEqual(len(fig.data),2)
        self.assertEqual(fig.layout.polar.bgcolor,'#15242B')
        self.assertEqual(tuple(fig.layout.polar.radialaxis.range),(0,100))
        self.assertEqual(tuple(trace.line.color for trace in fig.data),PLAYER_COLORS)
        self.assertEqual(list(fig.data[0].r),t.Percentile.tolist()+[t.Percentile.iloc[0]])
        self.assertEqual(fig.data[1].name,'Second')
        fig.to_json()
        empty,_ = percentile_profile(self.engine,q,min_minutes=99999)
        self.assertEqual(len(radar_figure([empty],['First']).data),0)

    def test_horizontal_figure(self):
        from src.scoutiq_app_support import horizontal_figure, PLAYER_COLORS
        import math
        fig = horizontal_figure(['x','y'],[('A',[60,float('nan')]),('B',[35,70])],axis_title='Percentile',percentile=True)
        self.assertEqual(fig.layout.barmode,'group')
        self.assertEqual(tuple(fig.layout.xaxis.range),(0,100))
        self.assertEqual(fig.data[0].orientation,'h')
        self.assertEqual(fig.data[1].marker.color,PLAYER_COLORS[1])
        self.assertTrue(math.isnan(fig.data[0].x[1]))
        self.assertEqual(fig.data[1].name,'B')
        fig.to_json()
        z = horizontal_figure(['x'],[('A',[-1.5])],axis_title='z')
        self.assertEqual(z.data[0].x[0],-1.5)
        self.assertIsNone(z.layout.xaxis.range)

if __name__ == '__main__': unittest.main()
