import unittest
import numpy as np
import pandas as pd
from src.scoutiq_advanced_comparison import (COLS, validate_group, aligned_metrics, shared_tables, wide_table, differences, unique_names, league_raw, consume_comparison_request, GROUP_REQUEST, GROUP_SELECTION, MODE_KEY, GROUP_MODE, PAIR_MODE, group_radar, group_bars)
from src.scoutiq_advanced_comparison_pdf import group_pdf
from install_advanced_comparison import patch_app, patch_navigation, patch_watchlists


def table(metrics, percentiles, peers=None):
    return pd.DataFrame([[m,m,1.2,p,n,'Context-dependent'] for m,p,n in zip(metrics,percentiles,peers or [30]*len(metrics))],columns=COLS)


class AdvancedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.keys=[('eng','2425',i,'Striker') for i in range(1,6)]
        self.tables=[table(['x','y','z'],[20,50,80]),table(['z','x','y'],[90,70,40]),table(['x','z'],[30,95])]

    def test_exact_group_identity(self):
        self.assertEqual(validate_group(self.keys),tuple(self.keys))
        for group in (self.keys[:1],self.keys+[('eng','2425',6,'Striker')],self.keys[:2]+self.keys[:1],self.keys[:2]+[('eng','2425',7,'Winger')],[('eng','2425',1),self.keys[1]]):
            with self.assertRaises(ValueError): validate_group(group)
        self.assertEqual(len(validate_group([self.keys[0],('eng','2324',1,'Striker')])),2)

    def test_metric_alignment_and_missing(self):
        a,b,c=aligned_metrics(self.tables)
        self.assertEqual(b.Percentile.tolist(),[70,40,90])
        self.assertTrue(pd.isna(c.Percentile.iloc[1]))
        self.assertEqual(shared_tables(self.tables)[0]['Feature ID'].tolist(),['x','z'])
        self.assertEqual(len(wide_table(self.tables,['a','b','c'])),3)

    def test_invalid_percentiles_remain_missing(self):
        t=table(['x','y','z'],[np.inf,-1,101]); self.assertTrue(aligned_metrics([t])[0].Percentile.isna().all())

    def test_metric_filter_empty(self):
        self.assertEqual(len(aligned_metrics(self.tables,['z'])[0]),1)
        self.assertTrue(aligned_metrics(self.tables,[])[0].empty)
        self.assertTrue(differences(aligned_metrics(self.tables,[]),['a','b','c']).empty)

    def test_gaps_signed_and_evidence_guard(self):
        a=table(['x','y','z'],[20,90,50]); b=table(['x','y','z'],[90,10,90],[10,9,10]); out=differences([a,b],['a','b'])
        self.assertEqual(out.Metric.tolist(),['x','z']); self.assertEqual(out['Gap (percentage points)'].tolist(),[70,40])
        self.assertEqual(differences([a,b],['a','b'],reference=1)['Gap (percentage points)'].tolist(),[-70,-40])

    def test_duplicate_names(self):
        rows=[dict(player='Same',season='2425',comp='eng',player_id=i) for i in [1,2]]
        self.assertEqual(len(set(unique_names(rows))),2)

    def test_league_scope(self):
        raw=pd.DataFrame({'minutes':[100,900]},index=pd.MultiIndex.from_tuples([('eng','2425',1,'Striker'),('ita','2425',2,'Striker')],names=['comp','season','player_id','role']))
        self.assertEqual(league_raw(raw,'ita').minutes.tolist(),[900]); self.assertIsNone(league_raw(None,'ita'))

    def test_routing(self):
        s={GROUP_REQUEST:self.keys[:3],'pair':('a','b')}; consume_comparison_request(s,'pair'); self.assertEqual(s[MODE_KEY],GROUP_MODE); self.assertNotIn('pair',s); self.assertNotIn(GROUP_REQUEST,s)
        s['_scoutiq_pair_compare_requested']=True; consume_comparison_request(s,'pair'); self.assertEqual(s[MODE_KEY],PAIR_MODE); self.assertNotIn(GROUP_SELECTION,s)

    def test_five_player_charts(self):
        ts=[table(['x','y','z'],[20,40,60])]*5; names=list('ABCDE')
        self.assertEqual(len(group_radar(ts,names).data),5); self.assertEqual(len(group_bars(ts,names).data),5)

    def test_pdf_in_memory(self):
        rows=[dict(player=n,primary_position='Striker',comp='eng',season='2425',player_id=i,profile_last_team='Club',minutes=900) for i,n in enumerate('ABCDE')]
        ts=[table(['x','y','z'],[20,40,60])]*5; names=list('ABCDE'); gap=differences(ts,names); dist=pd.DataFrame({'Profile':names[1:],'RMS distance':[0.0,0.1,None,0.3]})
        pdf=group_pdf(rows,names,ts,0,'All covered leagues',gap,dist,notes='A & B < C',written=[None]*5)
        self.assertTrue(pdf.startswith(b'%PDF-')); self.assertGreater(len(pdf),1000)

    def test_installer_anchors(self):
        import ast
        s='def comparison(engine, profiles):\n    pass\n\ndef main():\n    pass\n'
        out=patch_app(s); ast.parse(out); self.assertIn('def _pair_comparison',out); self.assertIn('comparison_mode',out)
        with self.assertRaises(RuntimeError):patch_app(out)
        ast.parse(patch_navigation('def request_comparison(state, a, b):\n    state[COMPARE_PAIR] = compare_pair(a,b)\n'))
        ast.parse(patch_watchlists("def demo():\n    st.button('Open player comparison',on_click=request_comparison,args=(st.session_state,*pair),key='wl_compare')\n"))

if __name__=='__main__': unittest.main()
