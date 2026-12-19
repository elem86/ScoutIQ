import unittest
from pathlib import Path
import pandas as pd
import numpy as np
from src.scoutiq_multi_role_search import search_multi_role,common_metrics
from src.scoutiq_criteria_search import Criterion
from src.scoutiq_recruitment_weights import Preference
from src.scoutiq_nine_role_similarity import ROLE,RKEY
from scripts.install_multi_role_search import patch_source,IMPORT,HOOK
ROOT=Path(__file__).resolve().parents[1]
CM='Central midfielder'; AM='Attacking midfielder'
class MultiRoleTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for role,base in [(CM,0),(AM,20)]:
            for i in range(1,11):
                rows.append(dict(comp='eng' if i%2 else 'ita',season='2526',player_id=i if role==CM else 100+i,**{ROLE:role},minutes=900,xa=(i+base)/10,key_passes=i*10,age_accepted=22))
        self.meta=pd.DataFrame(rows); self.raw=self.meta.set_index(RKEY)
    def search(self,**kw):
        args=dict(roles=[CM,AM],season='2526',metric='xa_p90',min_minutes=1,top_k=100); args.update(kw)
        return search_multi_role(self.raw,self.meta,**args)
    def test_pooled_vs_role_relative(self):
        p,a=self.search(); q,b=self.search(benchmark='within_position')
        self.assertEqual(a['peer_counts']['xa_p90'],{'Combined':20}); self.assertEqual(b['peer_counts']['xa_p90'],{CM:10,AM:10})
        self.assertEqual(p.loc[p.player_id.eq(10),'pct__xa_p90'].iloc[0],47.5); self.assertEqual(q.loc[q.player_id.eq(10),'pct__xa_p90'].iloc[0],95)
        self.assertEqual(p.player_id.tolist(),q.player_id.tolist()) # raw leaderboard unchanged
    def test_filter_independence(self):
        p,a=self.search(); q,b=self.search(leagues=['ita']); self.assertEqual(a['peer_counts'],b['peer_counts']); np.testing.assert_allclose(q['pct__xa_p90'],p.set_index('player_id').loc[q.player_id,'pct__xa_p90'])
    def test_global_dedup(self):
        self.meta.loc[self.meta.player_id.eq(110),'player_id']=10; self.raw=self.meta.set_index(RKEY)
        p,a=self.search(); q,b=self.search(distinct_players=False)
        self.assertEqual(len(p),19); self.assertEqual(len(q),20); self.assertEqual(p.iloc[0][ROLE],AM); self.assertEqual(a['peer_counts'],b['peer_counts'])
    def test_weighted_and_required(self):
        p,_=self.search(criteria=[Criterion('xa_p90','highest',50)],preferences=[Preference('key_passes_p90',weight=2),Preference('xa_p90')]); self.assertTrue(p[ROLE].eq(AM).all()); self.assertEqual(p.iloc[0].player_id,110); np.testing.assert_allclose(p.weighted_fit,p['contribution__key_passes_p90']+p['contribution__xa_p90'])
    def test_missing_evidence(self):
        self.meta.loc[self.meta.player_id.eq(110),'key_passes']=np.nan; self.raw=self.meta.set_index(RKEY)
        p,a=self.search(preferences=[Preference('key_passes_p90')]); self.assertNotIn(110,p.player_id.tolist()); self.assertEqual(a['missing_weighted'],1)
        q,b=self.search(benchmark='within_position',preferences=[Preference('key_passes_p90')]); self.assertTrue(q[ROLE].eq(CM).all()); self.assertEqual(b['peer_counts']['key_passes_p90'][AM],9)
    def test_shared_options(self):
        self.meta.loc[self.meta[ROLE].eq(AM),'key_passes']=np.nan; self.raw=self.meta.set_index(RKEY)
        m=common_metrics(self.raw,[CM,AM],'2526'); self.assertIn('xa_p90',m); self.assertNotIn('key_passes_p90',m); self.assertNotIn('saves_p90',m)
    def test_no_candidates(self):
        p,a=self.search(leagues=[]); self.assertTrue(p.empty); self.assertEqual(a['ranked_population'],0)
    def test_invalid(self):
        for args in [dict(roles=[CM]),dict(roles=[CM,CM]),dict(benchmark='invalid'),dict(metric='saves_p90'),dict(roles=[CM,'No role'])]:
            with self.assertRaises(ValueError): self.search(**args)
    def test_no_mutation(self):
        r=self.raw.copy(deep=True); m=self.meta.copy(deep=True); self.search(); pd.testing.assert_frame_equal(r,self.raw);pd.testing.assert_frame_equal(m,self.meta)
    def test_patch(self):
        s=(ROOT/'src/scoutiq_criteria_ui.py').read_text(encoding='utf-8-sig').replace(IMPORT+'\n','').replace(HOOK+'\n',''); p=patch_source(s)
        self.assertEqual(patch_source(p),p); self.assertEqual(p.replace(IMPORT+'\n','').replace(HOOK+'\n',''),s)
        with self.assertRaises(ValueError): patch_source(s.replace('saved_search_rows=template_panel(profiles,raw)','pass'))
