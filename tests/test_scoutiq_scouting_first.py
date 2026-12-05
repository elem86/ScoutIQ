"""Scouting and model eligibility are separate, including cross-season profiles."""
import unittest
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_app_support import (
    scouting_catalog, descriptive_percentiles, resolve_display_profile,
    sample_label, prepare_raw_feature_table, discover, role_options, profile_key,
)
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine

ROLE='position_group_observed'
KEY=['comp','season','player_id',ROLE]
AM='Attacking midfielder'

class ScoutingFirstTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for pid in range(20,30):
            rows.append(dict(comp='ita',season='2526',player_id=pid,position_group_observed=AM,
                             primary_position=AM,season_start=2025,minutes=1000,split='holdout',
                             player=f'Player {pid}',profile_last_team='Club',career_status='Active',
                             recruitment_excluded=False,age_accepted=24,age_estimated_lower=24,
                             age_estimated_upper=24,birth_date_status='Accepted',cluster_id=0,
                             archetype='Example',assignment_warning=None,role_shift_warning=None,
                             z__a=.1,z__b=.2))
        self.engine=NineRoleSimilarityEngine(pd.DataFrame(rows),pd.DataFrame([
            dict(primary_position=AM,matrix_column=f,weight=.5) for f in ('z__a','z__b')]))
        self.ml=self.engine.profiles()
        raw=[dict(comp='ita',season='2526',player_id=pid,position_group_observed=AM,
                  minutes=1000,player=f'Player {pid}',profile_last_team='Club',xg_p90=pid/100)
             for pid in range(20,31)] # 11 peers, one not in ML index
        for pid,mins in [(1,627),(2,400),(3,800),(4,180)]:
            raw.append(dict(comp='ita',season='2526',player_id=pid,position_group_observed=AM,
                            minutes=mins,player=f'Scout {pid}',profile_last_team='Scout club',
                            goals=1,xg_p90=.25))
        raw.extend([dict(comp='ita',season='2425',player_id=1,position_group_observed=AM,
                         minutes=1200,player='Scout 1',profile_last_team='Previous club',xg_p90=9),
                    dict(comp='ita',season='2526',player_id=1,position_group_observed='Central midfielder',
                         minutes=900,player='Scout 1',profile_last_team='Scout club',xg_p90=9)])
        self.raw=pd.DataFrame(raw).set_index(KEY)
        self.catalog=scouting_catalog(self.ml,self.raw)

    def test_all_recorded_rows_catalogued(self):
        self.assertEqual(len(self.catalog),len(self.raw))
        self.assertEqual(int(self.catalog.ml_ready.sum()),10)
        self.assertEqual(len(discover(self.catalog,name='Scout 1',min_minutes=1)),3)
        self.assertEqual(len(discover(self.catalog,name='Scout 2',min_minutes=450)),0)
        self.assertEqual(len(discover(self.catalog,name='Scout 2',min_minutes=1)),1)

    def test_627_400_800_descriptive_profiles(self):
        for pid,minutes in [(1,627),(2,400),(3,800),(4,180)]:
            q,ready=resolve_display_profile(self.engine,self.ml,self.raw,('ita','2526',pid,AM))
            self.assertFalse(ready)
            self.assertEqual(q.minutes,minutes)
            self.assertEqual(q.player,f'Scout {pid}')
            self.assertEqual(q.profile_last_team,'Scout club')
            table,n=descriptive_percentiles(q,self.raw)
            self.assertEqual(n,11)
            feature=table.loc[table['Feature ID'].eq('xg_p90')].iloc[0]
            self.assertAlmostEqual(feature.Percentile,100*5.5/11)
            self.assertEqual(feature['Benchmark n'],11)
            with self.assertRaises(KeyError): self.engine.reference('ita','2526',pid,AM)

    def test_missing_metric_visible_without_fake_zero(self):
        q,_=resolve_display_profile(self.engine,self.ml,self.raw,('ita','2526',1,AM))
        t,_=descriptive_percentiles(q,self.raw)
        missing=t.loc[t['Feature ID'].eq('xa_p90')].iloc[0]
        self.assertTrue(pd.isna(missing.Percentile))
        self.assertTrue(pd.isna(missing['Source feature value']))
        t,_=descriptive_percentiles(q,self.raw,min_peers=12)
        xg=t.loc[t['Feature ID'].eq('xg_p90')].iloc[0]
        self.assertTrue(pd.isna(xg.Percentile));self.assertEqual(xg['Source feature value'],.25)

    def test_all_roles_without_same_season_ml(self):
        q,_=resolve_display_profile(self.engine,self.ml,self.raw,('ita','2526',1,AM))
        self.assertEqual({k[-1] for k in role_options(self.ml,q,self.raw)},{AM,'Central midfielder'})
        historical,_=resolve_display_profile(self.engine,self.ml,self.raw,('ita','2425',1,AM))
        self.assertEqual(historical.profile_last_team,'Previous club')
        self.assertEqual(historical.season_start,2024)

    def test_merged_winger_rates_and_latest_wide_club(self):
        old=pd.DataFrame([dict(comp='ita',season='2526',player_id=1,position_group_observed=r,
            minutes=m,player='Scout',profile_last_team=c,profile_last_appearance=d)
            for r,m,c,d in [('Wide midfielder',100,'Earlier','2025-10-01'),('Winger',80,'Later','2026-01-01'),('Central midfielder',900,'Other role','2026-04-01')]])
        merged=pd.DataFrame([dict(comp='ita',season='2526',player_id=1,position_group_observed='Winger',minutes=180,goals=2,assists=1,xg=.6,xa=.2,shots=5)])
        raw=prepare_raw_feature_table(old,merged)
        w=raw.loc[('ita','2526',1,'Winger')]
        self.assertEqual(w.profile_last_team,'Later');self.assertEqual(w.player,'Scout')
        self.assertAlmostEqual(w.xg_p90,.3);self.assertEqual(w.goals_p90,1)
        self.assertEqual(w.minutes,180);self.assertEqual(len(raw),2)

    def test_sample_boundaries_and_fallback(self):
        self.assertEqual([sample_label(m) for m in (1,179,180,449,450,899,900,1799,1800)],
                         ['Very limited','Very limited','Limited','Limited','Emerging','Emerging','Standard','Standard','Established'])
        self.assertEqual(len(scouting_catalog(self.ml,None)),len(self.ml))

if __name__=='__main__': unittest.main()
