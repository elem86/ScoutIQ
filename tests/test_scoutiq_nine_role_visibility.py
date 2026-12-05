"""Non-ML recorded-role display: 627-minute AM and 180-minute Winger."""
import unittest
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_app_support import (
    role_options, resolve_display_profile, position_attacking_totals,
    prepare_raw_feature_table, role_scouting_percentiles,
)
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine


class RecordedRoleVisibilityTests(unittest.TestCase):
    def setUp(self):
        self.role_cm = 'Central midfielder'
        self.role_wb = 'Wide defensive role'
        self.role_am = 'Attacking midfielder'
        self.role_w = 'Winger'
        self.k = ('ita', '2526', 10)
        index_rows = []
        for pid,role,minutes in [(10,self.role_cm,1350), (10,self.role_wb,920),
                                 (11,self.role_am,1000), (12,self.role_am,1100),
                                 (11,self.role_w,1000), (12,self.role_w,1100)]:
            index_rows.append(dict(comp='ita',season='2526',player_id=pid,
                position_group_observed=role,primary_position=role,minutes=minutes,
                season_start=2025,split='holdout',player=f'Player {pid}',
                profile_last_team='Test club',career_status='Active',
                recruitment_excluded=False,age_accepted=25,age_estimated_lower=25,
                age_estimated_upper=25,birth_date_status='Observed',cluster_id=0,
                archetype='Existing model',assignment_warning=None,
                role_shift_warning=None,z__metric_a=.1,z__metric_b=.2))
        self.engine = NineRoleSimilarityEngine(pd.DataFrame(index_rows),
            pd.DataFrame([{'primary_position':r,'matrix_column':f,'weight':.5}
                for r in [self.role_cm,self.role_wb,self.role_am,self.role_w]
                for f in ['z__metric_a','z__metric_b']]))
        self.profiles = self.engine.profiles()
        raw_rows = []
        for pid,role,minutes,goals in [(10,self.role_cm,1350,3),
                (10,self.role_wb,920,1), (10,self.role_am,627,5),
                (10,self.role_w,180,2), (11,self.role_am,1000,1),
                (12,self.role_am,1100,2), (11,self.role_w,1000,1),
                (12,self.role_w,1100,1), (10,self.role_am,690,3)]:
            season='2425' if minutes==690 else '2526'
            raw_rows.append(dict(comp='ita',season=season,player_id=pid,
                position_group_observed=role, minutes=minutes,
                primary_position=role,player=f'Player {pid}',
                profile_last_team='Source club',goals=goals,assists=goals/2,
                xg=goals+.2,xa=goals/3, xg_p90=goals/minutes*90,
                goals_p90=goals/minutes*90,xa_p90=goals/minutes*30))
        self.raw = pd.DataFrame(raw_rows).set_index(
            ['comp','season','player_id','position_group_observed'])
        self.q = self.engine.reference(*self.k,self.role_cm)

    def test_all_four_recorded_positions_visible(self):
        choices=role_options(self.profiles,self.q,self.raw)
        self.assertEqual([x[-1] for x in choices],
                         [self.role_cm,self.role_wb,self.role_am,self.role_w])
        self.assertEqual(len(choices),4)
        # A different season's same-role appearances must not be combined.
        am_row= self.raw.loc[('ita','2526',10,self.role_am)]
        self.assertEqual(am_row.minutes,627)
        wing_row=self.raw.loc[('ita','2526',10,self.role_w)]
        self.assertEqual(wing_row.minutes,180)

    def test_627_am_view_without_model_profile(self):
        key=(*self.k,self.role_am)
        row,is_ml=resolve_display_profile(self.engine,self.profiles,self.raw,key)
        self.assertFalse(is_ml)
        self.assertEqual(row.primary_position,self.role_am)
        self.assertEqual(row.minutes,627)
        self.assertEqual(row.profile_last_team,'Source club')
        self.assertEqual(row.player,'Player 10')
        self.assertNotIn('z__metric_a',row.index)
        self.assertIn('no ML-ready',row.archetype)
        self.assertEqual(position_attacking_totals(self.raw,row)['goals'],5)
        table,n=role_scouting_percentiles(self.engine,row,self.raw)
        self.assertEqual(n,2)
        self.assertIn('xg_p90',table['Feature ID'].to_list())

    def test_180_winger_view_no_false_eligibility(self):
        key=(*self.k,self.role_w)
        row,is_ml=resolve_display_profile(self.engine,self.profiles,self.raw,key)
        self.assertFalse(is_ml)
        self.assertEqual(row.minutes,180)
        self.assertEqual(position_attacking_totals(self.raw,row)['goals'],2)
        table,n=role_scouting_percentiles(self.engine,row,self.raw)
        self.assertEqual(n,2)
        self.assertIn('xg_p90',table['Feature ID'].to_list())
        with self.assertRaises(KeyError):
            self.engine.reference(*key)

    def test_indexed_roles_remain_unmodified(self):
        for role in [self.role_cm,self.role_wb]:
            key=(*self.k,role)
            row,ready=resolve_display_profile(self.engine,self.profiles,self.raw,key)
            self.assertTrue(ready)
            original=self.engine.reference(*key)
            self.assertEqual(row.archetype,original.archetype)
            self.assertEqual(row.minutes,original.minutes)
            self.assertEqual(row.z__metric_a,original.z__metric_a)

    def test_no_fabricated_unknown_role(self):
        with self.assertRaises(KeyError):
            resolve_display_profile(self.engine,self.profiles,self.raw,
                (*self.k,'Striker'))

    def test_missing_raw_preserves_original_options(self):
        self.assertEqual(len(role_options(self.profiles,self.q,None)),2)
        with self.assertRaises(KeyError):
            resolve_display_profile(self.engine,self.profiles,None,
                (*self.k,self.role_am))

    def test_merged_winger_not_double_counted(self):
        # Source holds a prior Winger + Wide midfielder row, but the UI only
        # receives a single position-specific merged Winger row.
        old=pd.DataFrame([dict(comp='ita',season='2526',player_id=10,
             position_group_observed='Wide midfielder',minutes=80),
             dict(comp='ita',season='2526',player_id=10,
             position_group_observed='Winger',minutes=100),
             dict(comp='ita',season='2526',player_id=10,
             position_group_observed='Central midfielder',minutes=1350)])
        merged=pd.DataFrame([dict(comp='ita',season='2526',player_id=10,
             position_group_observed='Winger',minutes=180)])
        out=prepare_raw_feature_table(old,merged)
        self.assertEqual(len(out),2)
        self.assertEqual(out.loc[('ita','2526',10,'Winger'),'minutes'],180)


if __name__=='__main__':
    unittest.main()
