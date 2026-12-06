import unittest
import numpy as np
import pandas as pd
from src.scoutiq_nine_role_similarity import ROLE,RKEY
from src.scoutiq_visual_analysis import population,filter_population,full_report,scatter_data,scatter_figure,pizza_figure

X='progressive_passes_p90'; Y='ball_recoveries_p90'; R='Central midfielder'
class VisualTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for i in range(20):
            rows.append(dict(comp='eng' if i<10 else 'ita',season='2526',player_id=i,**{ROLE:R},minutes=900,player=f'Player {i}',profile_last_team='Club',season_start=2025,progressive_passes=i*10,ball_recoveries=(20-i)*10,age_accepted=20 if i<10 else 28,recruitment_excluded=False))
        rows.append(dict(rows[-1],player_id=20,minutes=400,progressive_passes=100,ball_recoveries=np.nan,age_accepted=np.nan,age_estimated_lower=21,age_estimated_upper=24))
        rows.append(dict(rows[-1],player_id=21,**{ROLE:'Winger'},minutes=900))
        rows.append(dict(rows[0],player_id=22,season='2425'))
        self.profiles=pd.DataFrame(rows); self.raw=self.profiles.set_index(RKEY)
    def pop(self,**kw): return population(self.raw,self.profiles,R,'2526',[X,Y],**kw)
    def test_role_season_minutes_and_independent_filters(self):
        f,a=self.pop(); self.assertEqual(len(f),21); self.assertEqual(a['benchmark_profiles'],20)
        q=filter_population(f,leagues=['ita'],min_minutes=1,age_max=24)
        self.assertEqual(q.player_id.tolist(),[20]); self.assertAlmostEqual(q['pct__'+X].iloc[0],100.)
    def test_peer_league_changes_benchmark(self):
        f,a=self.pop(peer_leagues=['eng']); self.assertEqual(a['peer_counts'][X],10); self.assertEqual(f.loc[f.player_id.eq(10),'pct__'+X].iloc[0],100)
    def test_peer_age_range(self):
        f,a=self.pop(peer_age_min=18,peer_age_max=23); self.assertEqual(a['benchmark_profiles'],10)
        self.assertEqual(a['peer_counts'][Y],10)
    def test_insufficient_peers_and_missing(self):
        f,a=self.pop(peer_leagues=[]); self.assertTrue(f['pct__'+X].isna().all()); self.assertEqual(a['benchmark_profiles'],0)
        f,a=self.pop(); self.assertTrue(f.loc[f.player_id.eq(20),Y].isna().all()); self.assertTrue(f.loc[f.player_id.eq(20),'pct__'+Y].isna().all())
    def test_exact_report(self):
        f,a=self.pop(); t=full_report(f,('ita','2526',20,R),[X,Y],a); self.assertEqual(t.iloc[0]['Value'],22.5); self.assertTrue(pd.isna(t.iloc[1]['Value']))
        with self.assertRaises(ValueError): full_report(f,('ita','2526',20,'Winger'),[X,Y],a)
    def test_scatter_finite_axes_and_nonnegative_bubbles(self):
        f,_=self.pop(); f['bubble']=1.; f.loc[f.player_id.eq(0),'bubble']=-1; f.loc[f.player_id.eq(1),'bubble']=np.nan
        d=scatter_data(f,X,Y,size='bubble'); self.assertEqual(len(d),18); self.assertTrue(d.chart_size.ge(0).all())
        d=scatter_data(f,X,Y,percentile=True); self.assertEqual(len(d),20); self.assertTrue(d.chart_x.between(0,100).all())
    def test_scatter_figure_highlights_exact_key(self):
        f,_=self.pop(); d=scatter_data(f,X,Y,size='minutes')
        fig=scatter_figure(d,x_label='X',y_label='Y',bubble=True,highlights=[('eng','2526',0,R)])
        self.assertEqual(len(fig.layout.shapes),2); self.assertEqual(fig.data[-1].name,'Highlighted'); self.assertEqual(list(fig.data[-1].text),['Player 0'])
    def test_pizza_missing_not_zero(self):
        fig=pizza_figure(pd.DataFrame({'Feature':['A','B','C'],'Percentile':[80,np.nan,0]})); self.assertEqual(list(fig.data[0].r),[80,0])
    def test_duplicate_keys_rejected(self):
        with self.assertRaises(ValueError): population(self.raw,pd.concat([self.profiles,self.profiles]),R,'2526',[X])
    def test_incomplete_catalogue_rejected(self):
        with self.assertRaisesRegex(ValueError,'catalogue is incomplete'):
            population(self.raw,self.profiles.iloc[1:],R,'2526',[X])
    def test_no_mutation(self):
        f=self.raw.copy(deep=True); p=self.profiles.copy(deep=True); self.pop(); pd.testing.assert_frame_equal(f,self.raw); pd.testing.assert_frame_equal(p,self.profiles)
if __name__=='__main__': unittest.main()
