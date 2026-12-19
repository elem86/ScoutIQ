import unittest
import importlib.util
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from src.scoutiq_team_profiles import (prepare_scope,team_summary,benchmark,metric_summary,squad_minutes,recent_matches,formation_summary,COUNTS,ROLE)
from install_team_statistical_profiles import patch_app


def inputs():
    fixtures=[]; appearances=[]
    for match, (home,away) in enumerate([(1,2),(2,1),(1,3),(3,1),(2,3),(3,2)],1):
        fixtures.append(dict(match_id=match,comp='eng',season='2526',date=f'2025-09-{match:02}',home_team_id=home,away_team_id=away,home_team=f'Club {home}',away_team=f'Club {away}',home_score=2,away_score=1,home_formation='4-3-3',away_formation='4-4-2'))
        for team in (home,away):
            for i in range(12):
                row=dict(match_id=match,team_id=team,player_id=team*100+i,player=f'Player {team*100+i}',minutes_played=90 if i<11 else 0,is_starter=i<11,position_group_observed='Wide midfielder' if i==0 else 'Striker',comp='eng',season='2526')
                row.update({c:1.0 for c in COUNTS}); row.update(passes=team*10,passes_completed=team*8,shots=2,shots_on_target=1,xg=0.1)
                appearances.append(row)
    return pd.DataFrame(fixtures),pd.DataFrame(appearances)

class TeamTests(unittest.TestCase):
    def setUp(self): self.m,self.a=inputs()
    def prepared(self): return prepare_scope(self.m,self.a)
    def test_two_sides_and_scores(self):
        f,_=self.prepared(); self.assertEqual(len(f),12); self.assertEqual(f.goals_for.sum(),18); self.assertEqual(f.points.sum(),18)
        g=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]; self.assertEqual((g.goals_for,g.goals_against,g.venue),(2,1,'Home'))
    def test_events_per_match_include_zero_minutes(self):
        f,_=self.prepared(); g=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]
        self.assertAlmostEqual(g.xg,1.2); self.assertEqual(g.passes,120); self.assertEqual(g.opp_passes,240); self.assertEqual(g.recorded_starters,11)
        t=team_summary(f); q=t[t.team_id=='1'].iloc[0]; self.assertEqual(q.matches,4); self.assertEqual(q.passes,120); self.assertAlmostEqual(q.pass_accuracy,80)
    def test_pass_share_paired_and_not_mean_ratio(self):
        f,_=self.prepared(); g=f[f.team_id=='1']; v,n,total=metric_summary(g,'pass_share'); self.assertEqual((n,total),(4,4)); self.assertAlmostEqual(v,100*480/(360*2+480*2))
    def test_missing_metric_never_zero(self):
        self.a.loc[0,'xg']=np.nan; f,_=self.prepared(); q=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]; opp=f[(f.match_id=='1')&(f.team_id=='2')].iloc[0]
        self.assertTrue(np.isnan(q.xg)); self.assertTrue(np.isnan(opp.opp_xg)); self.assertTrue(np.isnan(q.xg_difference)); self.assertTrue(q.event_coverage); self.assertEqual(q.passes,120)
        val,n,total=metric_summary(f[f.team_id=='1'],'xgf'); self.assertEqual((n,total),(3,4)); self.assertAlmostEqual(val,1.2)
    def test_missing_side_retains_results(self):
        self.a=self.a[~((self.a.match_id==1)&(self.a.team_id==1))]; f,_=self.prepared(); q=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]; opp=f[(f.match_id=='1')&(f.team_id=='2')].iloc[0]
        self.assertFalse(q.event_coverage); self.assertEqual(q.points,3); self.assertTrue(np.isnan(q.xg)); self.assertTrue(np.isnan(opp.combined_passes)); self.assertTrue(opp.event_coverage)
    def test_missing_side_coverage_flags_are_nonnullable(self):
        self.a=self.a.loc[~((self.a.match_id==1)&(self.a.team_id==1))].copy()
        self.a['is_starter']=self.a.is_starter.astype('boolean')
        f,_=self.prepared()
        for col in ('event_coverage','opponent_coverage'):
            self.assertEqual(f[col].dtype,np.dtype('bool'))
            self.assertFalse(f[col].isna().any())
        q=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]
        opp=f[(f.match_id=='1')&(f.team_id=='2')].iloc[0]
        self.assertFalse(q.event_coverage)
        self.assertTrue(q.opponent_coverage)
        self.assertTrue(opp.event_coverage)
        self.assertFalse(opp.opponent_coverage)
        self.assertTrue(pd.isna(q.xg))
        self.assertTrue(pd.isna(opp.opp_xg))
        self.assertTrue(pd.isna(opp.combined_passes))
        s=team_summary(f).set_index('team_id')
        self.assertEqual(s.loc['1','event_matches'],3)
        self.assertEqual(s.loc['2','paired_event_matches'],3)
    def test_ten_starters_excluded(self):
        self.a.loc[0,'is_starter']=False; f,_=self.prepared(); q=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]
        self.assertFalse(q.event_coverage); self.assertTrue(np.isnan(q.passes)); self.assertEqual(q.points,3)
    def test_invalid_ratio_not_cancelled(self):
        self.a.loc[0,'passes_completed']=11; f,_=self.prepared(); g=f[(f.match_id=='1')&(f.team_id=='1')].iloc[0]; self.assertTrue(np.isnan(g.passes_completed)); self.assertEqual(g.passes,120)
    def test_missing_source_column(self):
        self.a=self.a.drop(columns='crosses'); f,_=self.prepared(); self.assertTrue(f.crosses.isna().all()); self.assertTrue(f.passes.notna().all())
    def test_duplicate_key_rejected(self):
        self.a=pd.concat([self.a,self.a.iloc[[0]]]); self.assertRaisesRegex(ValueError,'Duplicate',self.prepared)
    def test_conflicting_team_rejected(self):
        self.a.loc[0,'team_id']=999; self.assertRaisesRegex(ValueError,'team does not match',self.prepared)
    def test_conflicting_season_rejected(self):
        self.a.loc[0,'season']='2425'; self.assertRaisesRegex(ValueError,'competition or season',self.prepared)
    def test_benchmark_numeric_and_min_coverage(self):
        f,_=self.prepared(); s=team_summary(f); t=benchmark(s,'1',min_matches=2,min_peers=3); self.assertAlmostEqual(t.loc[t['Metric ID']=='passes','Percentile'].iloc[0],100/6)
        self.assertTrue(benchmark(s,'1').Percentile.isna().all()); s.loc[s.team_id=='1','n__passes']=1; t=benchmark(s,'1',min_matches=2,min_peers=2); self.assertTrue(np.isnan(t.loc[t['Metric ID']=='passes','Percentile'].iloc[0]))
    def test_venue_scope(self):
        f,_=self.prepared(); s=team_summary(f[f.venue=='Away']); self.assertTrue(s.matches.eq(2).all()); self.assertTrue(s.points.eq(0).all())
    def test_squad_minutes_and_wide_role(self):
        f,a=self.prepared(); t=squad_minutes(a,'1',['1','2']); self.assertEqual(t.Minutes.sum(),1980); self.assertEqual(len(t),11); self.assertEqual(t.loc[t.player_id=='100','Role'].iloc[0],'Winger'); self.assertNotIn('111',t.player_id.tolist())
    def test_formations_and_form(self):
        f,_=self.prepared(); g=f[f.team_id=='1']; t=formation_summary(g); self.assertEqual(t.Matches.sum(),4); self.assertAlmostEqual(t['Share (%)'].sum(),100); self.assertEqual(len(recent_matches(g,5)),4)
    def test_ratio_zero_denominator(self):
        frame=pd.DataFrame({'passes_completed':[0,0],'passes':[0,0]}); v,n,total=metric_summary(frame,'pass_accuracy'); self.assertTrue(np.isnan(v))
    def test_no_appearance_rows_results_preserved(self):
        f,_=prepare_scope(self.m,self.a.iloc[:0]); self.assertEqual(len(f),12); self.assertFalse(f.event_coverage.any()); self.assertTrue(f.xg.isna().all()); self.assertEqual(f.points.sum(),18)
    def test_transfer_is_club_scoped(self):
        # A player can appear for a different club in another fixture of the same season.
        self.a.loc[(self.a.match_id==5)&(self.a.player_id==300),'player_id']=100
        f,a=self.prepared(); club1=squad_minutes(a,'1',f.loc[f.team_id=='1','match_id']); club3=squad_minutes(a,'3',f.loc[f.team_id=='3','match_id'])
        self.assertEqual(club1.loc[club1.player_id=='100','Minutes'].sum(),360)
        self.assertEqual(club3.loc[club3.player_id=='100','Minutes'].sum(),90)
    def test_weighted_ratio(self):
        t=pd.DataFrame({'passes_completed':[1,90],'passes':[2,100]}); v,n,total=metric_summary(t,'pass_accuracy'); self.assertAlmostEqual(v,100*91/102)
    @unittest.skipUnless(importlib.util.find_spec('pyarrow'),'PyArrow not installed')
    def test_parquet_scope_loader(self):
        from src.scoutiq_team_profiles import read_fixtures,load_scope,source_paths
        with tempfile.TemporaryDirectory() as tmp:
            mpath,apath=source_paths(tmp); mpath.parent.mkdir(parents=True)
            self.m.to_parquet(mpath,index=False); self.a.to_parquet(apath,index=False)
            m=read_fixtures(tmp); f,a=load_scope(tmp,m,'eng','2526'); self.assertEqual(len(f),12); self.assertEqual(len(a),144)
    def test_guarded_installer(self):
        sample="from src.scoutiq_pca_maps_ui import pca_page\n\ndef main():\n    pages=['PCA player maps', 'Watchlists']\n    if reload:\n        load_position_usage.clear()\n    if page == 'PCA player maps':\n        pass\n"
        new=patch_app(sample); self.assertIn('Team statistical profiles',new); self.assertEqual(patch_app(new),new); self.assertRaises(ValueError,patch_app,'pass\n')

if __name__=='__main__': unittest.main()
