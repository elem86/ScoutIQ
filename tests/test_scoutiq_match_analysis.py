import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from src.scoutiq_match_analysis import (prepare_matches, reconcile_usage, filter_matches, available_metrics, match_values, rolling_performance, rolling_display, recent_form, consistency, performance_figure, load_player_matches, source_paths, source_stamp)
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_history import UNCLASSIFIED
from scripts.install_match_analysis import patch_source, install, ANCHOR_IMPORT, ANCHOR_CALL, IMPORT, CALL


def source(n=25):
    a=pd.DataFrame({'match_id':range(1,n+1),'player_id':[7]*n,'team_id':[1 if i%2==0 else 2 for i in range(n)],'is_starter':[True if i%2==0 else False for i in range(n)],'position':['MC']*n,'minutes_played':[90 if i%2==0 else 10 for i in range(n)],ROLE:['Central midfielder']*n,'goals':[1 if i%2==0 else 0 for i in range(n)],'assists':[0]*n,'xg':[.3]*n,'xa':[.1]*n,'passes':[30 if i%2==0 else 2 for i in range(n)],'passes_completed':[24 if i%2==0 else 2 for i in range(n)],'saves':[0]*n})
    m=pd.DataFrame({'match_id':range(1,n+1),'comp':['ita']*n,'season':['2526']*n,'date':pd.date_range('2025-08-01',periods=n,freq='7D'),'home_team_id':[1]*n,'away_team_id':[2]*n,'home_team':['A']*n,'away_team':['B']*n})
    return a,m


def frame(n=25):
    a,m=source(n); return prepare_matches(a,m,7)


class MatchEvidence(unittest.TestCase):
    def test_identity_chronology_team_and_starter(self):
        a,m=source(5); f=prepare_matches(a.iloc[::-1],m.iloc[::-1],7)
        self.assertEqual(f.match_id.tolist(),list(map(str,range(1,6))))
        self.assertEqual(f.team.tolist(),['A','B','A','B','A']); self.assertEqual(f.opponent.tolist(),['B','A','B','A','B']); self.assertEqual(f.venue.tolist(),['Home','Away','Home','Away','Home']); self.assertEqual(f.starter.tolist(),['Starter','Substitute','Starter','Substitute','Starter'])
    def test_zero_minutes_and_wide_role_and_unclassified(self):
        a,m=source(5); a.loc[0,ROLE]='Wide midfielder'; a.loc[1,ROLE]='Winger'; a.loc[2,ROLE]=None; a.loc[3,'minutes_played']=0
        f=prepare_matches(a,m,7); self.assertEqual(f[ROLE].tolist(),['Winger','Winger',UNCLASSIFIED,'Central midfielder']); self.assertEqual(f.minutes.sum(),280)
    def test_duplicate_unmatched_invalid_date_and_team(self):
        a,m=source(5)
        for aa,mm in [(pd.concat([a,a.iloc[:1]]),m),(a,pd.concat([m,m.iloc[:1]])),(a,m.iloc[1:]),(a,m.assign(date=pd.NaT)),(a.assign(team_id=3),m),(a.assign(minutes_played=-1),m),(a.assign(comp='eng'),m)]:
            with self.subTest():
                with self.assertRaises(ValueError): prepare_matches(aa,mm,7)
    def test_other_players_not_included(self):
        a,m=source(5); f=prepare_matches(pd.concat([a,a.assign(player_id=8)]),m,7); self.assertEqual(len(f),5)
    def test_reconciliation_and_mismatch(self):
        a,m=source(5); a.loc[0,ROLE]='Wide midfielder'; a.loc[1,ROLE]='Winger'; a.loc[2,ROLE]='Unknown'; f=prepare_matches(a,m,7)
        u=pd.DataFrame({'comp':['ita']*4,'season':['2526']*4,'player_id':[7]*4,ROLE:['Wide midfielder','Winger','__UNMAPPED__','Central midfielder'],'minutes':[90,10,90,100]})
        self.assertEqual(reconcile_usage(f,u,7),3)
        for broken in [u.iloc[1:],u.assign(minutes=u.minutes+1),pd.concat([u,u.iloc[:1]])]:
            with self.assertRaises(ValueError): reconcile_usage(f,broken,7)
    def test_filter_comp_season_role(self):
        a,m=source(5); a.loc[0,ROLE]='Winger'; m.loc[1,'comp']='eng'; m.loc[2,'season']='2425'; f=prepare_matches(a,m,7)
        self.assertEqual(len(filter_matches(f,comp='ita',season='2526',role='Central midfielder')),2)
        self.assertEqual(len(filter_matches(f,role='Winger')),1)
        self.assertEqual(len(filter_matches(f)),5)
    def test_goalkeeper_scope_and_missing_metrics(self):
        f=frame(5); self.assertNotIn('saves_p90',available_metrics(f)); self.assertIn('goals_p90',available_metrics(f)); self.assertNotIn('aerials_p90',available_metrics(f))
        g=f.assign(**{ROLE:'Goalkeeper'}); self.assertIn('saves_p90',available_metrics(g)); self.assertIn('saves_p90',available_metrics(g,'Goalkeeper'))
    def test_empty_source(self):
        a,m=source(5); f=prepare_matches(a.iloc[:0],m,7); self.assertTrue(f.empty)
        u=pd.DataFrame(columns=['comp','season','player_id',ROLE,'minutes']); self.assertEqual(reconcile_usage(f,u,7),0)


    def test_empty_reconciliation_does_not_merge(self):
        f=frame(5).iloc[:0]
        u=pd.DataFrame(columns=['comp','season','player_id',ROLE,'minutes'])
        with patch.object(pd.DataFrame,'merge',side_effect=AssertionError('Empty reconciliation must not merge')):
            self.assertEqual(reconcile_usage(f,u,7),0)

    def test_one_sided_empty_reconciliation_rejected(self):
        f=frame(5)
        u=pd.DataFrame({'comp':['ita'],'season':['2526'],'player_id':[7],ROLE:['Central midfielder'],'minutes':[290]})
        with patch.object(pd.DataFrame,'merge',side_effect=AssertionError('Empty reconciliation must not merge')):
            for matches,usage in [(f.iloc[:0],u),(f,u.iloc[:0]),(f,u.assign(minutes=0)),(f,u.assign(player_id=8))]:
                with self.subTest():
                    with self.assertRaisesRegex(ValueError,'do not reconcile'):
                        reconcile_usage(matches,usage,7)

    def test_empty_after_zero_minutes_or_other_player(self):
        f=frame(5).iloc[:0]
        u=pd.DataFrame({'comp':['ita'],'season':['2526'],'player_id':[7],ROLE:['Central midfielder'],'minutes':[0]})
        self.assertEqual(reconcile_usage(f,u,7),0)
        self.assertEqual(reconcile_usage(f,u.assign(player_id=8,minutes=90),7),0)


class MatchCalculations(unittest.TestCase):
    def test_weighted_rate_not_mean_and_recent(self):
        f=frame(5); r=rolling_performance(f,['goals_p90','goals','goal_assists_p90'],5)
        self.assertTrue(r['value__goals_p90'].iloc[:4].isna().all()); self.assertAlmostEqual(r['value__goals_p90'].iloc[-1],270/290); self.assertEqual(r.window_minutes.iloc[-1],290); self.assertEqual(r['value__goals'].iloc[-1],3); self.assertAlmostEqual(r['value__goal_assists_p90'].iloc[-1],270/290)
        self.assertNotAlmostEqual(r['value__goals_p90'].iloc[-1],match_values(f,['goals_p90'])['value__goals_p90'].mean())
        s=recent_form(f,['goals_p90'],5); self.assertTrue(s['complete']); self.assertAlmostEqual(s['values']['goals_p90'],270/290)
    def test_ratios_sum_attempts_and_minimum(self):
        f=frame(5); r=rolling_performance(f,['pass_accuracy_pct_benchmark'],5); self.assertAlmostEqual(r['value__pass_accuracy_pct_benchmark'].iloc[-1],100*76/94)
        f['passes']=2; f['passes_completed']=1; self.assertEqual(match_values(f,['pass_accuracy_pct_benchmark'])['value__pass_accuracy_pct_benchmark'].iloc[0],50); self.assertTrue(rolling_performance(f,['pass_accuracy_pct_benchmark'],5)['value__pass_accuracy_pct_benchmark'].isna().all())
    def test_invalid_ratio_does_not_cancel(self):
        f=frame(5); f.loc[1,'passes_completed']=3; r=rolling_performance(f,['pass_accuracy_pct_benchmark'],5); self.assertTrue(r['value__pass_accuracy_pct_benchmark'].isna().all())
    def test_missing_is_not_zero_and_other_metrics_survive(self):
        f=frame(5); f.loc[1,'goals']=np.nan; r=rolling_performance(f,['goals_p90','xa_p90','aerials_p90'],5); self.assertTrue(r['value__goals_p90'].isna().all()); self.assertTrue(r['value__aerials_p90'].isna().all()); self.assertAlmostEqual(r['value__xa_p90'].iloc[-1],45/290)
    def test_no_lookahead_and_all_windows(self):
        f=frame(25)
        for w in [5,10,20]:
            r=rolling_performance(f,['goals_p90'],w); self.assertEqual(r['value__goals_p90'].notna().sum(),26-w)
            for i in [w-1,24]:
                sl=f.iloc[i-w+1:i+1]; self.assertAlmostEqual(r['value__goals_p90'].iloc[i],90*sl.goals.sum()/sl.minutes.sum())
            self.assertAlmostEqual(recent_form(f,['goals_p90'],w)['values']['goals_p90'],r['value__goals_p90'].iloc[-1])
    def test_partial_recent_and_empty(self):
        f=frame(3); s=recent_form(f,['goals_p90'],5); self.assertFalse(s['complete']); self.assertEqual(s['appearances'],3); self.assertEqual(s['minutes'],190); self.assertAlmostEqual(s['values']['goals_p90'],180/190); self.assertTrue(rolling_performance(f,['goals_p90'],5)['value__goals_p90'].isna().all()); self.assertEqual(recent_form(f.iloc[:0],['goals_p90'],5)['appearances'],0)
    def test_difference_and_overflow(self):
        f=frame(20); f['passes']=np.array([30000]*20,dtype=np.int16); f['assists']=1; f['xa']=.25
        r=rolling_performance(f,['passes_p90','assists_minus_xa_p90'],20); self.assertAlmostEqual(r['value__passes_p90'].iloc[-1],90*600000/1000); self.assertAlmostEqual(r['value__assists_minus_xa_p90'].iloc[-1],90*15/1000)
    def test_consistency_counts_and_min_minutes(self):
        f=frame(5); f.loc[2,'goals']=np.nan; t=consistency(f,['goals_p90','xa_p90'],30); self.assertEqual(t.eligible_matches.tolist(),[3,3]); self.assertEqual(t.valid_matches.tolist(),[2,3]); self.assertTrue(pd.isna(t.iloc[0]['std'])); self.assertAlmostEqual(t.iloc[1]['std'],0); self.assertAlmostEqual(t.iloc[1].iqr,0)
    def test_chart_multiple_units_and_colors(self):
        f=frame(10); ms=['goals_p90','xa_p90','pass_accuracy_pct_benchmark','goals']; a=performance_figure(match_values(f,ms),ms); b=performance_figure(rolling_performance(f,ms,5),ms,rolling=True); self.assertEqual(len(a.data),4); self.assertEqual([t.line.color for t in a.data],[t.line.color for t in b.data]); self.assertEqual(a.data[0].yaxis,a.data[1].yaxis); self.assertNotEqual(a.data[0].yaxis,a.data[2].yaxis); self.assertNotEqual(a.data[2].yaxis,a.data[3].yaxis); self.assertTrue(all(not t.connectgaps for t in b.data)); self.assertEqual(len(set(t.yaxis for t in performance_figure(match_values(f,ms),ms,separate_scales=True).data)),4)
    def test_bad_windows_and_metrics(self):
        f=frame(5)
        with self.assertRaises(ValueError): rolling_performance(f,['goals'],3)
        with self.assertRaises(ValueError): recent_form(f,['unknown'],5)


class RollingDisplay(unittest.TestCase):
    def test_last_n_endpoints_with_warmup(self):
        f=frame(25)
        for w in (5,10,20):
            r=rolling_display(f,['goals_p90'],w,display_limit=w)
            self.assertEqual(len(r),w)
            self.assertEqual(r.appearance.tolist(),list(range(26-w,26)))
            self.assertEqual(r.window_complete.sum(),min(w,26-w))
            for row in r.itertuples():
                sl=f.iloc[max(0,row.appearance-w):row.appearance]
                self.assertEqual(row.window_appearances,len(sl))
                self.assertEqual(row.window_minutes,sl.minutes.sum())
            self.assertAlmostEqual(r['value__goals_p90'].iloc[-1],recent_form(f,['goals_p90'],w)['values']['goals_p90'])

    def test_full_only_excludes_warmup(self):
        f=frame(25)
        r=rolling_display(f,['goals_p90'],20,display_limit=20,include_partial=False)
        self.assertEqual(len(r),6); self.assertTrue(r.window_complete.all())
        self.assertEqual(r.appearance.tolist(),list(range(20,26)))
        self.assertEqual(r['value__goals_p90'].tolist(),rolling_performance(f,['goals_p90'],20)['value__goals_p90'].dropna().tolist())

    def test_independent_range_does_not_recalculate_windows(self):
        f=frame(30); a=rolling_display(f,['goals_p90'],10); b=rolling_display(f,['goals_p90'],10,display_limit=5)
        pd.testing.assert_frame_equal(a.tail(5).reset_index(drop=True),b)
        self.assertTrue(b.window_complete.all())
        self.assertEqual(b.window_appearances.tolist(),[10]*5)

    def test_partial_weighted_and_no_future_evidence(self):
        f=frame(25); r=rolling_display(f,['goals_p90','goals','pass_accuracy_pct_benchmark'],20)
        for i in (0,1,4,18,19,24):
            sl=f.iloc[max(0,i-19):i+1]
            self.assertAlmostEqual(r['value__goals_p90'].iloc[i],90*sl.goals.sum()/sl.minutes.sum())
            self.assertEqual(r['value__goals'].iloc[i],sl.goals.sum())
            self.assertAlmostEqual(r['value__pass_accuracy_pct_benchmark'].iloc[i],100*sl.passes_completed.sum()/sl.passes.sum())
        changed=f.copy(); changed.loc[5:,'goals']=100
        pd.testing.assert_series_equal(r['value__goals_p90'].iloc[:5],rolling_display(changed,['goals_p90'],20)['value__goals_p90'].iloc[:5])

    def test_partial_missing_and_ratio_thresholds(self):
        f=frame(5); f.loc[1,'goals']=np.nan; f['passes']=2; f['passes_completed']=1
        r=rolling_display(f,['goals_p90','xa_p90','pass_accuracy_pct_benchmark'],20)
        self.assertTrue(r['value__goals_p90'].iloc[1:].isna().all()); self.assertTrue(r['value__xa_p90'].notna().all()); self.assertTrue(r['value__pass_accuracy_pct_benchmark'].isna().all())

    def test_short_and_empty_history(self):
        f=frame(3); r=rolling_display(f,['goals_p90'],20,display_limit=20)
        self.assertEqual(len(r),3); self.assertFalse(r.window_complete.any())
        self.assertAlmostEqual(r['value__goals_p90'].iloc[-1],recent_form(f,['goals_p90'],20)['values']['goals_p90'])
        self.assertTrue(rolling_display(f,['goals_p90'],20,include_partial=False).empty)
        self.assertTrue(rolling_display(f.iloc[:0],['goals_p90'],20).empty)

    def test_chart_marks_partial_and_preserves_appearance_numbers(self):
        r=rolling_display(frame(25),['goals_p90','xa_p90'],20,display_limit=20)
        fig=performance_figure(r,['goals_p90','xa_p90'],rolling=True)
        for trace in fig.data:
            self.assertEqual(list(trace.x),list(range(6,26)))
            self.assertEqual(list(trace.marker.symbol),['circle-open']*14+['circle']*6)
            self.assertEqual(list(trace.customdata[0][6:]),[6,20,'Partial'])
            self.assertEqual(list(trace.customdata[-1][6:]),[20,20,'Full'])
            self.assertIn('Window:',trace.hovertemplate)
            self.assertFalse(trace.connectgaps)

    def test_invalid_display_limit(self):
        for n in (0,-1,1.5):
            with self.assertRaises(ValueError): rolling_display(frame(5),['goals_p90'],5,display_limit=n)


class MatchIntegration(unittest.TestCase):
    def test_installer_preserves_existing_app(self):
        original=ANCHOR_IMPORT+'\nfrom elsewhere import custom_similarity\n\ndef full_profile():\n'+ANCHOR_CALL+'\n    custom_similarity()\n    extended_profile_panel(q, raw, profiles)\n'
        patched=patch_source(original); self.assertEqual(patched.replace(IMPORT+'\n','').replace(CALL+'\n',''),original); self.assertEqual(patch_source(patched),patched)
    def test_refuses_unrecognized_and_partial(self):
        for s in ['def full_profile():\n    pass\n',ANCHOR_IMPORT+'\n'+IMPORT+'\ndef full_profile():\n'+ANCHOR_CALL+'\n']:
            with self.assertRaises(ValueError): patch_source(s)
    def test_crlf_and_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'src').mkdir()
            for n in ['scoutiq_match_analysis.py','scoutiq_match_ui.py']: (p/'src'/n).touch()
            app=p/'streamlit_app_v4.py'; original=(ANCHOR_IMPORT+'\n\ndef full_profile():\n'+ANCHOR_CALL+'\n').replace('\n','\r\n').encode(); app.write_bytes(original)
            backup=install(p); self.assertEqual(backup.read_bytes(),original); self.assertIn(b'\r\n',app.read_bytes()); self.assertIsNone(install(p))
    def test_source_paths(self):
        with tempfile.TemporaryDirectory() as d:
            a,m=source_paths(d); a.parent.mkdir(parents=True); a.write_bytes(b'a'); m.write_bytes(b'b'); before=source_stamp(d); a.write_bytes(b'aa'); self.assertNotEqual(before,source_stamp(d))
    def test_parquet_loader_real_fixture_if_available(self):
        try: import pyarrow
        except ImportError: self.skipTest('PyArrow unavailable in build environment')
        with tempfile.TemporaryDirectory() as d:
            a,m=source(5); p,q=source_paths(d); p.parent.mkdir(parents=True); pd.concat([a,a.assign(player_id=8)]).to_parquet(p,index=False); m.to_parquet(q,index=False); f=load_player_matches(d,7); self.assertEqual(len(f),5); self.assertEqual(f.player_id.unique().tolist(),[7])

if __name__=='__main__': unittest.main()
