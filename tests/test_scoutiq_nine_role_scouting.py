"""Nine-role editorial scouting metrics: identity, cohort and role separation."""
import unittest
import numpy as np
import pandas as pd

from src.scoutiq_nine_role_app_support import (
    SCOUTING_METRICS_BY_ROLE, prepare_raw_feature_table,
    position_attacking_totals, role_scouting_percentiles,
)
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine


class ScoutingMetricsTests(unittest.TestCase):
    def setUp(self):
        self.cm = 'Central midfielder'
        self.wb = 'Wide defensive role'
        rows = []
        for pid,role,minutes,start in [
            (10,self.cm,1000,2025),(10,self.wb,950,2025),
            (11,self.cm,1100,2025),(12,self.cm,1200,2025),
            (11,self.wb,1150,2025),(12,self.wb,1250,2025),
            (13,self.cm,950,2024),(14,self.wb,1010,2024),
        ]:
            season='2526' if start==2025 else '2425'
            rows.append(dict(comp='ita',season=season,player_id=pid,
                position_group_observed=role,primary_position=role,
                season_start=start,minutes=minutes,split='holdout',
                player=f'Player {pid}',profile_last_team='Example FC',
                career_status='Unknown',recruitment_excluded=False,
                age_accepted=24,age_estimated_lower=23,age_estimated_upper=25,
                birth_date_status='Accepted',cluster_id=0,
                archetype='Test',assignment_warning='None',role_shift_warning='None',
                z__metric_a=.1,z__metric_b=.2))
        index = pd.DataFrame(rows)
        registry=pd.DataFrame([dict(primary_position=role,matrix_column=feat,weight=.5)
            for role in (self.cm,self.wb) for feat in ('z__metric_a','z__metric_b')])
        self.engine=NineRoleSimilarityEngine(index,registry)
        self.cm_row=self.engine.reference('ita','2526',10,self.cm)
        self.wb_row=self.engine.reference('ita','2526',10,self.wb)
        raw_rows=[]
        for r in rows:
            # Make the two roles differ substantially, with known xG and output.
            cm=r['position_group_observed']==self.cm
            pid=r['player_id']; base=(pid-10)*.01
            raw_rows.append(dict(comp=r['comp'],season=r['season'],player_id=pid,
                position_group_observed=r['position_group_observed'],
                goals=4 if cm else 1, assists=5 if cm else 2,
                xg=3.4 if cm else 0.4, xa=3.0 if cm else 1.2,
                xg_p90=(.32 if cm else .04)+base,xa_p90=(.25 if cm else .09)+base,
                goals_p90=(.25 if cm else .05)+base,
                assists_p90=(.33 if cm else .06)+base,
                progressive_passes_p90=(4 if cm else 2)+base,
                passes_final_third_p90=(9 if cm else 3)+base,
                ball_recoveries_p90=(5 if cm else 7)+base,
                interceptions_p90=(1 if cm else 2)+base,
                tackles_won_p90=(1 if cm else 3)+base,
                crosses_completed_p90=(.2 if cm else 2)+base,
                xa_p90_context=0))
        self.raw=pd.DataFrame(raw_rows).set_index(
            ['comp','season','player_id','position_group_observed'])

    def test_all_nine_roles_have_distinct_scoping(self):
        self.assertEqual(len(SCOUTING_METRICS_BY_ROLE),9)
        self.assertNotEqual(SCOUTING_METRICS_BY_ROLE[self.cm],SCOUTING_METRICS_BY_ROLE[self.wb])
        self.assertIn('xg_p90',SCOUTING_METRICS_BY_ROLE[self.cm])
        self.assertIn('xg_p90',SCOUTING_METRICS_BY_ROLE[self.wb])

    def test_attacking_output_is_exact_role(self):
        cm=position_attacking_totals(self.raw,self.cm_row)
        wb=position_attacking_totals(self.raw,self.wb_row)
        self.assertEqual(cm,{'goals':4.,'assists':5.,'xg':3.4,'xa':3.})
        self.assertEqual(wb,{'goals':1.,'assists':2.,'xg':.4,'xa':1.2})

    def test_missing_total_is_not_zero_or_other_role(self):
        unknown=self.cm_row.copy();unknown['player_id']=999
        self.assertTrue(all(x is None for x in position_attacking_totals(self.raw,unknown).values()))
        incomplete=self.raw.drop(columns=['xg'])
        self.assertIsNone(position_attacking_totals(incomplete,self.cm_row)['xg'])

    def test_scouting_radar_dimensions_follow_role(self):
        cm,n_cm=role_scouting_percentiles(self.engine,self.cm_row,self.raw)
        wb,n_wb=role_scouting_percentiles(self.engine,self.wb_row,self.raw)
        self.assertEqual((n_cm,n_wb),(3,3))
        self.assertIn('Goals / 90',cm.Feature.tolist())
        self.assertNotIn('Goals / 90',wb.Feature.tolist())
        self.assertIn('Tackles won / 90',wb.Feature.tolist())
        self.assertNotIn('Tackles won / 90',cm.Feature.tolist())
        self.assertTrue(cm.Percentile.between(0,100).all())
        self.assertTrue(wb.Percentile.between(0,100).all())

    def test_other_season_and_role_excluded(self):
        cm,n=role_scouting_percentiles(self.engine,self.cm_row,self.raw)
        self.assertEqual(n,3)
        row=cm.loc[cm['Feature ID'].eq('xg_p90')].iloc[0]
        self.assertEqual(row['Benchmark n'],3)
        # Own position and two same-role peers; no wide defenders or 2024 rows.
        self.assertAlmostEqual(row['Percentile'],100/6)

    def test_per_metric_missing_values_excluded(self):
        raw=self.raw.copy()
        raw.loc[('ita','2526',11,self.cm),'xg_p90']=np.nan
        cm,n=role_scouting_percentiles(self.engine,self.cm_row,raw)
        row=cm.loc[cm['Feature ID'].eq('xg_p90')].iloc[0]
        self.assertEqual(n,3)
        self.assertEqual(row['Benchmark n'],2)
        self.assertTrue(0<=row['Percentile']<=100)

    def test_no_raw_data_means_no_invented_percentiles(self):
        table,n=role_scouting_percentiles(self.engine,self.cm_row,None)
        self.assertEqual(n,0)
        self.assertTrue(table.empty)


if __name__=='__main__':unittest.main()
