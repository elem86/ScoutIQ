"""Pure UI helper regression tests; no data files or Streamlit server needed."""
import unittest
import numpy as np
import pandas as pd

from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine, ROLE, RKEY
from src.scoutiq_nine_role_app_support import (
    profile_key, profile_label, role_options, compare_profiles, comparison_names,
    display_table, prepare_raw_feature_table, raw_values,
    position_usage_table, usage_total, percentile_profile, radar_figure,
)


def demo_engine():
    rows=[]
    for comp,season,pid,role,minutes,z in [
        ('ita','2425',10,'Central midfielder',1000,.0),
        ('ita','2425',10,'Defensive midfielder',950,.4),
        ('ita','2425',11,'Central midfielder',1100,1.0),
        ('ita','2526',10,'Central midfielder',1200,.2),
        ('eng','2526',12,'Winger',1500,.6),
        ('eng','2526',13,'Winger',1050,.3),
    ]:
        start=2000+int(season[:2])
        rows.append(dict(comp=comp,season=season,player_id=pid,
                         position_group_observed=role,primary_position=role,
                         season_start=start,minutes=minutes,split='holdout',
                         player='Same Player' if pid==10 else f'Player {pid}',
                         profile_last_team='Example FC',career_status='Unknown',
                         recruitment_excluded=False,age_accepted=23,
                         age_estimated_lower=22,age_estimated_upper=24,
                         birth_date_status='Estimated',cluster_id=1,
                         archetype='Example archetype',assignment_warning='None',
                         role_shift_warning='None',z__metric_a=z,z__metric_b=z/2))
    reg=pd.DataFrame([{'primary_position':r,'matrix_column':c,'weight':.5}
                      for r in ['Central midfielder','Defensive midfielder','Winger']
                      for c in ['z__metric_a','z__metric_b']])
    return NineRoleSimilarityEngine(pd.DataFrame(rows),reg)


class NineRoleSupportTests(unittest.TestCase):
    def setUp(self):
        self.engine=demo_engine()
        self.profiles=self.engine.profiles()

    def test_four_part_profile_selection(self):
        rows=self.profiles.loc[self.profiles.player_id.eq(10)&self.profiles.season.eq('2425')]
        keys=[profile_key(r) for _,r in rows.iterrows()]
        self.assertEqual(len(keys),2)
        self.assertEqual(len(set(keys)),2)
        self.assertTrue(all(len(k)==4 for k in keys))
        self.assertNotEqual(keys[0],keys[1])
        self.assertNotEqual(profile_label(rows.iloc[0]),profile_label(rows.iloc[1]))
        for k in keys:self.assertEqual(self.engine.reference(*k)[ROLE],k[3])

    def test_role_options_are_exact_season_and_competition(self):
        target=self.engine.reference('ita','2425',10,'Central midfielder')
        found=role_options(self.profiles,target)
        self.assertEqual(len(found),2)
        self.assertEqual({k[-1] for k in found},{'Central midfielder','Defensive midfielder'})
        self.assertTrue(all(k[1]=='2425' for k in found))

    def test_comparison_same_role_only(self):
        a=('ita','2425',10,'Central midfielder')
        b=('ita','2425',11,'Central midfielder')
        table,dist=compare_profiles(self.engine,a,b)
        self.assertEqual(len(table),2)
        self.assertAlmostEqual(dist,np.sqrt((1.0+.25)/2))
        with self.assertRaisesRegex(ValueError,'same recorded positional'):
            compare_profiles(self.engine,a,('ita','2425',10,'Defensive midfielder'))

    def test_raw_join_requires_position_and_merged_winger(self):
        base=pd.DataFrame([
            dict(comp='ita',season='2425',player_id=10,position_group_observed='Central midfielder',passes_p90=45.0),
            dict(comp='ita',season='2425',player_id=10,position_group_observed='Defensive midfielder',passes_p90=55.0),
            dict(comp='eng',season='2526',player_id=12,position_group_observed='Wide midfielder',passes_p90=27.0),
            dict(comp='eng',season='2526',player_id=12,position_group_observed='Winger',passes_p90=38.0),
            dict(comp='eng',season='2526',player_id=12,position_group_observed='__UNMAPPED__',passes_p90=1.0),
        ])
        wing=pd.DataFrame([dict(comp='eng',season='2526',player_id=12,position_group_observed='Winger',passes_p90=34.0)])
        merged=prepare_raw_feature_table(base,wing)
        self.assertEqual(len(merged),3)
        a=self.engine.reference('ita','2425',10,'Central midfielder')
        b=self.engine.reference('ita','2425',10,'Defensive midfielder')
        w=self.engine.reference('eng','2526',12,'Winger')
        self.assertEqual(raw_values(merged,a,['passes_p90']),[45.])
        self.assertEqual(raw_values(merged,b,['passes_p90']),[55.])
        self.assertEqual(raw_values(merged,w,['passes_p90']),[34.])
        self.assertTrue(np.isnan(raw_values(merged,a,['unknown'])[0]))
        self.assertEqual(len(merged.loc[('eng','2526',12)]),1)

    def test_raw_duplicate_key_fails(self):
        data=pd.DataFrame([dict(comp='eng',season='2526',player_id=1,position_group_observed='Winger',minutes=1)])
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            prepare_raw_feature_table(data,pd.concat([data,data],ignore_index=True))

    def test_usage_wide_merge_and_unknown_minutes(self):
        u=pd.DataFrame([dict(comp='eng',season='2526',player_id=12,position_group_observed=r,minutes=v)
            for r,v in [('Wide midfielder',250),('Winger',300),('Full-back',600),('__UNMAPPED__',100)]])
        q=self.engine.reference('eng','2526',12,'Winger')
        result=position_usage_table(u,q)
        self.assertEqual(usage_total(result),1250)
        self.assertEqual(result.set_index('Position').loc['Winger','Minutes'],550)
        self.assertEqual(result.set_index('Position').loc['Full-back','Minutes'],600)
        self.assertEqual(result.set_index('Position').loc['Unclassified substitute','Minutes'],100)
        self.assertAlmostEqual(result['Share (%)'].sum(),100.,places=1)

    def test_usage_same_name_other_season_excluded(self):
        usage=pd.DataFrame([
            dict(comp='ita',season='2425',player_id=10,position_group_observed='Central midfielder',minutes=1000),
            dict(comp='ita',season='2526',player_id=10,position_group_observed='Central midfielder',minutes=1200),
        ])
        a=self.engine.reference('ita','2425',10,'Central midfielder')
        self.assertEqual(usage_total(position_usage_table(usage,a)),1000)

    def test_compare_labels_same_player_across_seasons(self):
        a=self.engine.reference('ita','2425',10,'Central midfielder')
        b=self.engine.reference('ita','2526',10,'Central midfielder')
        self.assertNotEqual(*comparison_names(a,b))
        self.assertIn('2024/25',comparison_names(a,b)[0])
        self.assertIn('2025/26',comparison_names(a,b)[1])

    def test_percentiles_and_radar(self):
        a=self.engine.reference('ita','2425',10,'Central midfielder')
        t,n=percentile_profile(self.engine,a)
        self.assertEqual(n,2)
        self.assertEqual(len(t),2)
        self.assertTrue(t.Percentile.between(0,100).all())
        self.assertEqual(len(radar_figure([t],['Sample']).data),1)

    def test_display_is_whitelist(self):
        p=self.profiles.copy()
        p['z__secret']=1.23
        table=display_table(p)
        self.assertIn('Position',table)
        self.assertNotIn('z__secret',table)
        self.assertNotIn('primary_position',table)
        self.assertTrue(table['Position'].isin(self.engine.roles).all())


if __name__ == '__main__':
    unittest.main()
