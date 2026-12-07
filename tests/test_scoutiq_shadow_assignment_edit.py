import copy
import unittest
from src.scoutiq_shadow_squads import (new_plan,assign,slots,assignment_destinations,reassign,slot_notes,validate_plan,coverage,export_csv)

class AssignmentEditTests(unittest.TestCase):
    def setUp(self):
        self.plan=new_plan()
    def add(self,plan,slot,tier,pid,name):
        return assign(plan,slot,tier,('ita','2526',pid,slots(plan['formation'])[slot]['role']),name,'Club',900)
    def test_promote_target(self):
        p=self.add(self.plan,'ST','Target 2',1,'Target'); original=copy.deepcopy(p)
        q=reassign(p,'ST','Target 2','ST','First choice')
        self.assertEqual(q['slots']['ST']['assignments'],{'First choice':p['slots']['ST']['assignments']['Target 2']})
        self.assertEqual(p,original)
    def test_swap_same_slot_preserves_both(self):
        p=self.add(self.plan,'ST','First choice',1,'Starter'); p=self.add(p,'ST','Target 1',2,'Target')
        q=reassign(p,'ST','Target 1','ST','First choice',confirm_swap=True)
        self.assertEqual(q['slots']['ST']['assignments']['First choice']['name'],'Target')
        self.assertEqual(q['slots']['ST']['assignments']['Target 1']['name'],'Starter')
        validate_plan(q)
    def test_swap_requires_confirmation(self):
        p=self.add(self.plan,'ST','First choice',1,'Starter'); p=self.add(p,'ST','Backup',2,'Backup'); original=copy.deepcopy(p)
        with self.assertRaisesRegex(ValueError,'Confirm swapping'): reassign(p,'ST','Backup','ST','First choice')
        self.assertEqual(p,original)
    def test_cross_slot_move(self):
        p=self.add(self.plan,'LCB','First choice',1,'Defender')
        q=reassign(p,'LCB','First choice','RCB','Backup')
        self.assertEqual(q['slots']['LCB']['assignments'],{})
        self.assertEqual(q['slots']['RCB']['assignments']['Backup'],p['slots']['LCB']['assignments']['First choice'])
    def test_cross_slot_swap_keeps_notes_and_priorities(self):
        p=self.add(self.plan,'LCB','Backup',1,'Left'); p=self.add(p,'RCB','First choice',2,'Right')
        p=slot_notes(p,'LCB','High','Left notes'); p=slot_notes(p,'RCB','Low','Right notes')
        q=reassign(p,'LCB','Backup','RCB','First choice',confirm_swap=True)
        self.assertEqual(q['slots']['LCB']['assignments']['Backup']['name'],'Right')
        self.assertEqual(q['slots']['RCB']['assignments']['First choice']['name'],'Left')
        for s in ('LCB','RCB'):
            for k in ('priority','requirements'): self.assertEqual(q['slots'][s][k],p['slots'][s][k])
    def test_destinations_compatible_and_excludes_self(self):
        p=self.add(self.plan,'LW','Target 1',1,'Winger'); p=self.add(p,'RW','Backup',2,'Other')
        d=assignment_destinations(p,'LW','Target 1')
        self.assertEqual(len(d),9); self.assertEqual({s for s,t in d},{'LW','RW'})
        self.assertNotIn(('LW','Target 1'),d); self.assertEqual(d[('RW','Backup')]['name'],'Other'); self.assertIsNone(d[('RW','First choice')])
        d[('RW','Backup')]['name']='Changed'; self.assertEqual(p['slots']['RW']['assignments']['Backup']['name'],'Other')
    def test_reject_wrong_role_same_destination_invalid_tier(self):
        p=self.add(self.plan,'ST','Backup',1,'Player')
        for d in [('GK','First choice'),('ST','Backup'),('ST','Invalid'),('XYZ','Backup')]:
            with self.subTest(d=d),self.assertRaises(ValueError): reassign(p,'ST','Backup',*d,confirm_swap=True)
    def test_reject_missing_source(self):
        for s,t in [('ST','First choice'),('XYZ','Backup'),('ST','Invalid')]:
            with self.subTest(s=s,t=t),self.assertRaises(ValueError): assignment_destinations(self.plan,s,t)
    def test_unavailable_snapshot_preserved(self):
        p=self.add(self.plan,'ST','Target 1',1,'Historical'); q=reassign(p,'ST','Target 1','ST','First choice')
        c=next(x for x in coverage(q,set()) if x['Slot']=='ST'); self.assertFalse(c['First choice available']); self.assertEqual(c['Unavailable profiles'],1)
        self.assertIn('Historical',export_csv('Plan',q).decode('utf-8-sig'))
    def test_move_back_to_original_restores_plan(self):
        p=self.add(self.plan,'ST','First choice',1,'Player'); q=reassign(p,'ST','First choice','ST','Backup')
        self.assertEqual(reassign(q,'ST','Backup','ST','First choice'),p)

if __name__=='__main__': unittest.main()
