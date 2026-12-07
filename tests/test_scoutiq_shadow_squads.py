import unittest
import copy
import csv
import io
from src.scoutiq_shadow_squads import *
from install_shadow_squads import patch,HOOKS

class ShadowTests(unittest.TestCase):
    def setUp(self):
        self.plan=new_plan(); self.k=('eng','2526',1,'Striker')
    def add(self,plan=None,slot='ST',tier='First choice',k=None,name='Example'):
        return assign(self.plan if plan is None else plan,slot,tier,self.k if k is None else k,name,'Club',900)
    def test_every_formation(self):
        for f in FORMATIONS:
            with self.subTest(f=f):
                p=new_plan(f); self.assertEqual(len(slots(f)),11); self.assertEqual(len(p['slots']),11); validate_plan(p)
    def test_assign_exact(self):
        p=self.add(); self.assertEqual(p['slots']['ST']['assignments']['First choice']['key'],list(self.k));self.assertEqual(self.plan['slots']['ST']['assignments'],{})
    def test_wrong_role(self):
        with self.assertRaises(ValueError): self.add(slot='GK')
    def test_duplicate_player_other_season(self):
        p=self.add()
        with self.assertRaises(ValueError): self.add(p,tier='Backup',k=('eng','2425',1,'Striker'))
    def test_duplicate_player_other_role(self):
        p=self.add()
        with self.assertRaises(ValueError): self.add(p,slot='GK',k=('eng','2526',1,'Goalkeeper'))
    def test_replace_tier(self):
        p=self.add(); p=self.add(p,k=('ita','2526',2,'Striker')); self.assertEqual(p['slots']['ST']['assignments']['First choice']['key'][2],2)
    def test_remove(self): self.assertEqual(remove(self.add(),'ST','First choice'),self.plan)
    def test_requirements(self):
        p=slot_notes(self.plan,'ST','High',' Finishing '); self.assertEqual(p['slots']['ST']['requirements'],'Finishing')
    def test_requirements_bad_priority(self):
        with self.assertRaises(ValueError): slot_notes(self.plan,'ST','urgent','')
    def test_change_formation_keeps_shared_slots(self):
        p=self.add(); p=change_formation(p,'4-2-3-1'); self.assertIn('First choice',p['slots']['ST']['assignments'])
    def test_change_formation_warns(self):
        p=self.add(); self.assertIn('ST',formation_losses(p,'3-5-2'))
        with self.assertRaises(ValueError): change_formation(p,'3-5-2')
        q=change_formation(p,'3-5-2',confirm_loss=True); self.assertNotIn('ST',q['slots']); self.assertIn('ST',p['slots'])
    def test_notes_alone_trigger_loss(self):
        p=slot_notes(self.plan,'DM','High','');self.assertIn('DM',formation_losses(p,'4-2-3-1'))
    def test_coverage_missing_profile(self):
        p=self.add(); r=next(x for x in coverage(p,set()) if x['Slot']=='ST'); self.assertFalse(r['First choice available']); self.assertEqual(r['Unavailable profiles'],1)
    def test_coverage_present(self):
        p=self.add(); r=next(x for x in coverage(p,{self.k}) if x['Slot']=='ST'); self.assertTrue(r['First choice available'])
    def test_comparison_order(self):
        k2=('ita','2526',2,'Striker');p=self.add();p=self.add(p,tier='Target 1',k=k2); self.assertEqual(slot_comparison(p,'ST',{k2,self.k}),[self.k,k2]); self.assertEqual(slot_comparison(p,'ST',{k2}),[k2])
    def test_csv_has_all_slots_and_safe_cells(self):
        p=self.add(name='=1+1'); rows=list(csv.DictReader(io.StringIO(export_csv('Plan',p).decode('utf-8-sig')))); self.assertEqual(len(rows),55); self.assertEqual(next(x['Player'] for x in rows if x['Slot']=='ST' and x['Assignment']=='First choice'),"'=1+1")
    def test_bad_key(self):
        for k in [('eng','2526',True,'Striker'),('eng','2526',1.5,'Striker'),('eng','2526',0,'Striker')]:
            with self.assertRaises(ValueError): self.add(k=k)
    def test_metadata_copy(self):
        p=metadata(self.plan,'Strategy','Club'); self.assertEqual(p['club_context'],'Club'); self.assertEqual(self.plan['notes'],'')
    def test_stale_revision(self):
        class Fake(SquadStore):
            def _run(self,*a,**k): return None
        with self.assertRaisesRegex(ValueError,'changed or removed'): Fake(lambda:None).save(1,1,'Name',self.plan)
    def test_installer(self):
        # Fixture uses the exact four observed hooks, including the sidebar and dispatch.
        s="from src.scoutiq_team_profiles_ui import team_page, clear_team_cache\ndef main():\n    page = st.sidebar.radio('Navigation', ['Overview', 'Team statistical profiles', 'Watchlists'], key='nav')\n    if page in ('Recruitment search','Visual analysis', 'Watchlists'):\n        pass\n    if page == 'Team statistical profiles':\n        pass\n"
        p=patch(s); self.assertIn('shadow_page(profiles, ROOT',p);self.assertEqual(patch(p),p)
        with self.assertRaises(ValueError): patch(s.replace('Team statistical profiles','Other'))
    def test_invalid_minutes(self):
        with self.assertRaises(ValueError): assign(self.plan,'ST','First choice',self.k,'Example','Club',1.2)

if __name__=='__main__': unittest.main()
