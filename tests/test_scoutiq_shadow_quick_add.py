import unittest
from unittest.mock import Mock
import tempfile
from pathlib import Path
import numpy as np
from src.scoutiq_shadow_squads import new_plan, assign, slot_notes, SquadStore
from src.scoutiq_shadow_quick_add import *
from install_shadow_quick_add import HOOKS, patch, prepare


def player(pid=1, role='Striker', season='2526'):
    return snapshot(dict(comp='ita',season=season,player_id=np.int64(pid),position_group_observed=role,
                         player=f'Player {pid}',profile_last_team='Club',minutes=np.float64(900)))


class QuickAddTests(unittest.TestCase):
    def setUp(self): self.plan=new_plan()
    def test_exact_snapshot(self):
        p=player();self.assertEqual(p['key'],('ita','2526',1,'Striker')); self.assertEqual(p['minutes'],900)
    def test_invalid_minutes(self):
        r=dict(comp='ita',season='2526',player_id=1,position_group_observed='Striker',player='P',profile_last_team='Club')
        for mins in (float('nan'),float('inf'),-1,2.5,True):
            with self.subTest(mins=mins),self.assertRaises(ValueError): snapshot(dict(r,minutes=mins))
    def test_compatible_positions(self):
        self.assertEqual(list(compatible_slots(new_plan('4-3-3'),'Winger')),['LW','RW'])
        self.assertEqual(list(compatible_slots(new_plan('3-5-2'),'Striker')),['LST','RST'])
    def test_add_empty_and_preserve_notes(self):
        p=slot_notes(self.plan,'ST','Normal','Clinical finisher'); q=add_empty(p,'ST','Target 1',player(),priority='High')
        self.assertEqual(q['slots']['ST']['priority'],'High'); self.assertEqual(q['slots']['ST']['requirements'],'Clinical finisher');self.assertFalse(p['slots']['ST']['assignments'])
    def test_no_overwrite(self):
        p=add_empty(self.plan,'ST','Target 1',player())
        self.assertNotIn('Target 1',compatible_slots(p,'Striker')['ST'])
        with self.assertRaises(ValueError): add_empty(p,'ST','Target 1',player(2))
    def test_wrong_role(self):
        with self.assertRaises(ValueError): add_empty(self.plan,'GK','Target 1',player())
    def test_duplicate_other_role_and_season(self):
        p=add_empty(self.plan,'ST','Target 1',player())
        with self.assertRaises(ValueError): add_empty(p,'GK','Backup',player(role='Goalkeeper',season='2425'))
    def test_full_slot(self):
        p=self.plan
        for i,t in enumerate(TIERS): p=add_empty(p,'ST',t,player(i+1))
        self.assertFalse(compatible_slots(p,'Striker'))
    def test_batch_preserves_existing_targets_and_first_choice(self):
        p=add_empty(self.plan,'ST','First choice',player(10));p=add_empty(p,'ST','Target 2',player(11))
        selected=[player(2),player(3)]; self.assertEqual([t for t,_ in batch_preview(p,'ST',selected)],['Target 1','Target 3'])
        q=add_batch(p,'ST',selected); a=q['slots']['ST']['assignments'];self.assertEqual(a['Target 2']['key'][2],11);self.assertEqual(a['First choice']['key'][2],10);self.assertEqual(a['Target 3']['key'][2],3)
    def test_batch_reject_capacity(self):
        p=add_empty(self.plan,'ST','Target 1',player(4))
        with self.assertRaises(ValueError): add_batch(p,'ST',[player(1),player(2),player(3)])
        self.assertEqual(len(p['slots']['ST']['assignments']),1)
    def test_batch_reject_duplicate_identity(self):
        with self.assertRaises(ValueError): add_batch(self.plan,'ST',[player(),player(season='2425')])
    def test_batch_reject_mixed_roles(self):
        with self.assertRaises(ValueError): add_batch(self.plan,'ST',[player(),player(2,'Goalkeeper')])
    def test_batch_reject_existing_player(self):
        p=add_empty(self.plan,'GK','First choice',player(1,'Goalkeeper'))
        with self.assertRaises(ValueError): add_batch(p,'ST',[player(2),player(1)])
    def test_batch_atomic_persistence(self):
        store=Mock(); row={'id':3,'revision':4,'name':'Summer'}; updated=add_batch(self.plan,'ST',[player(),player(2)])
        persist(store,row,updated);store.save.assert_called_once_with(3,4,'Summer',updated)
    def test_stale_write_not_retried(self):
        store=Mock(); store.save.side_effect=ValueError('Scenario was changed');
        with self.assertRaisesRegex(ValueError,'changed'): persist(store,{'id':3,'revision':4,'name':'Summer'},self.plan)
        self.assertEqual(store.save.call_count,1)
    def test_installer_all_hooks_and_idempotence(self):
        fixtures={
            'streamlit_app_v4.py': 'def save_profile_button(row,key,label):\n'+HOOKS['streamlit_app_v4.py'][0][0]+'\ndef preview():\n    if True:\n'+HOOKS['streamlit_app_v4.py'][1][0]+'def main():\n'+HOOKS['streamlit_app_v4.py'][2][0],
            'src/scoutiq_watchlists_ui.py':'def watch():\n    if True:\n'+HOOKS['src/scoutiq_watchlists_ui.py'][0][0]+'\n',
            'src/scoutiq_criteria_ui.py':'def search():\n'+HOOKS['src/scoutiq_criteria_ui.py'][0][0]+'\n',
            'src/scoutiq_multi_role_ui.py':'def search():\n'+HOOKS['src/scoutiq_multi_role_ui.py'][0][0]+'\n',
        }
        for path,src in fixtures.items():
            with self.subTest(path=path):
                out=patch(path,src);self.assertNotEqual(out,src);self.assertEqual(patch(path,out),out)
    def test_missing_hook_rejected(self):
        with self.assertRaises(ValueError): patch('src/scoutiq_watchlists_ui.py','pass\n')
    def test_requires_original_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,'streamlit_app_v4.py').write_text('pass\n')
            with self.assertRaisesRegex(ValueError,'original Shadow Squads'): prepare(tmp)

if __name__=='__main__': unittest.main()
