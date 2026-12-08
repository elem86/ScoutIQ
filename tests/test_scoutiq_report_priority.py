import json
import sqlite3
import unittest
from unittest.mock import Mock, patch
from src.scoutiq_report_priority import (read_profiles, select_profiles, catalogue_ages,
    completion, resume_selected, print_plan, tier, season_start)


class PriorityTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT);
        CREATE TABLE llm(k TEXT,model TEXT,digest TEXT,status TEXT,draft TEXT,error TEXT,seconds REAL,PRIMARY KEY(k,model,digest));''')
        self.ages = {}
        self.keys = {}
        specs = [(1,'2526','Winger',1200,22),(2,'2526','Centre-back',1900,26),
                 (3,'2526','Winger',1600,25),(4,'2526','Winger',600,21),
                 (5,'2425','Centre-back',1700,23),(6,'2324','Winger',2000,22),
                 (7,'2526','Centre-back',700,25),(8,'2425','Winger',800,None),
                 (9,'2526','Winger',100,20),(10,'2526','Centre-back',500,None),
                 (11,'2526','Centre-back',450,23),(12,'2425','Winger',900,26)]
        for pid,s,role,m,age in specs:
            self.add(pid,s,role,m,age)
        self.profiles = read_profiles(self.db,self.ages)

    def add(self,pid,s,role,m,age):
        key=['ita',s,pid,role]; k=json.dumps(key); self.keys[pid]=k
        rec=dict(key=key,sample='sample',minutes=m,ml_ready=m>=450,evidence=[])
        self.db.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(k,role,'sample',json.dumps(rec),'{}'))
        if age is not None: self.ages[tuple(key)]=(m,age<=23)
        self.db.commit()

    def ids(self,profiles): return [json.loads(p.k)[2] for p in profiles]
    def select(self,strategy='recruitment',limit=None): return select_profiles(self.profiles,strategy,limit)
    def saved(self,pid,status='needs_review',digest='d',draft='old'):
        self.db.execute('INSERT INTO llm VALUES(?,?,?,?,?,?,?)',(self.keys[pid],'m',digest,status,draft,None,10.0)); self.db.commit()
    def marker(self,version='v'):
        self.db.execute('INSERT INTO meta VALUES(?,?)',('llm_prompt_version:m:d',version)); self.db.commit()
    def run_plan(self,selected,fn,budget=60):
        resume_selected(self.db,'m','d',selected,budget,refine_fn=fn,prompt_version='v')

    def test_priority_tiers_and_role_balance(self):
        self.assertEqual(self.ids(self.select()),[2,3,1,11,4,5,12,6,7,10,8,9])
    def test_nested_prefix_and_input_order(self):
        a=self.select(limit=4); b=self.select(limit=8)
        self.assertEqual(a,b[:4]); self.assertEqual(b,select_profiles(list(reversed(self.profiles)),'recruitment',8))
    def test_latest_only(self):
        self.assertEqual(set(self.ids(self.select('latest'))),{1,2,3,4,7,9,10,11})
    def test_all_full(self): self.assertEqual(len(self.select('all')),12)
    def test_balanced_delegates_original(self):
        f=Mock(return_value=[self.keys[9],self.keys[2]])
        self.assertEqual(self.ids(select_profiles(self.profiles,'balanced',2,balanced_sampler=f)),[9,2]); self.assertEqual(f.call_args.args[1],2)
    def test_unknown_age_and_minutes_mismatch(self):
        ages=dict(self.ages); ages[('ita','2526',4,'Winger')]=(601,True)
        profiles=read_profiles(self.db,ages)
        self.assertFalse(next(p for p in profiles if p.k==self.keys[4]).young)
        self.assertFalse(next(p for p in profiles if p.k==self.keys[10]).young)
    def test_age_conservative(self):
        class C:
            def to_dict(self,kind):
                base=dict(comp='ita',season='2526',position_group_observed='Winger',minutes=600)
                return [dict(base,player_id=1,age_accepted=23),dict(base,player_id=2,age_estimated_lower=21,age_estimated_upper=24),dict(base,player_id=3,age_estimated_lower=21,age_estimated_upper=23),dict(base,player_id=4,age_estimated_upper=21),dict(base,player_id=5,age_accepted=float('nan'))]
        r=catalogue_ages(C()); self.assertEqual([r[('ita','2526',i,'Winger')][1] for i in range(1,6)],[True,False,True,False,False])
    def test_exact_evidence_identity_required(self):
        self.db.execute('UPDATE reports SET role=? WHERE k=?',('Striker',self.keys[1]))
        with self.assertRaisesRegex(ValueError,'identity'): read_profiles(self.db)
    def test_season_codes(self):
        self.assertEqual(season_start('2526'),2025)
        for bad in ('2025','2527','2025/26','bad'):
            with self.assertRaises(ValueError): season_start(bad)
    def test_existing_success_outside_and_inside_retained(self):
        self.saved(2);self.saved(9);self.marker();f=Mock(return_value={'overview':'new'})
        self.run_plan(self.select(limit=3),f)
        self.assertEqual(f.call_count,2);self.assertEqual(completion(self.db,'m','d')[0],{self.keys[i] for i in (2,9,3,1)})
        self.assertEqual(self.db.execute('SELECT draft FROM llm WHERE k=?',(self.keys[2],)).fetchone()[0],'old')
        self.run_plan(self.select(limit=3),f);self.assertEqual(f.call_count,2)
    def test_retry_errors_and_digest_isolation(self):
        self.saved(2,'error'); self.saved(3,digest='different');f=Mock(return_value={})
        self.run_plan(self.select(limit=2),f)
        self.assertEqual(f.call_count,2);self.assertEqual(completion(self.db,'m','d')[0],{self.keys[2],self.keys[3]})
        self.assertEqual(completion(self.db,'m','different')[0],{self.keys[3]})
    def test_prompt_change_refuses(self):
        self.saved(2);self.marker('old');f=Mock()
        with self.assertRaisesRegex(ValueError,'different prompt'): self.run_plan(self.select(),f)
        f.assert_not_called()
    def test_three_errors_stop(self):
        f=Mock(side_effect=RuntimeError('failed'));self.run_plan(self.select(),f)
        self.assertEqual(f.call_count,3);self.assertEqual(len(completion(self.db,'m','d')[1]),3)
    def test_budget_exhausted(self):
        f=Mock();self.run_plan(self.select(),f,0);f.assert_not_called()
    def test_dry_run_plan_no_writes_and_counts(self):
        self.saved(2);self.saved(9);p=Mock();before=list(self.db.iterdump())
        print_plan(self.db,self.profiles,self.select(limit=3),'m',printer=p)
        s=' '.join(c.args[0] for c in p.call_args_list)
        self.assertIn('2 overall; 1 in plan; 2 remaining',s);self.assertIn('900+ minutes: 3',s)
        self.assertEqual(before,list(self.db.iterdump()))
    def test_empty_and_invalid(self):
        self.assertEqual(select_profiles([],'all',None),[])
        with self.assertRaises(ValueError):self.select('bad')
        with self.assertRaises(ValueError):self.select(limit=0)

if __name__=='__main__': unittest.main()
