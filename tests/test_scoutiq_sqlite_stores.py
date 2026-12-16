"""Run in the installed ScoutIQ checkout; all data goes to temporary SQLite."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src.scoutiq_watchlists import WatchlistStore
from src.scoutiq_shadow_squads import SquadStore, new_plan
from src.scoutiq_recruitment_templates import RecruitmentTemplateStore, built_in_templates
from src.scoutiq_workspace import UniqueViolation

class RuntimeStoreTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{'SCOUTIQ_WORKSPACE_DB':str(Path(temp.name)/'workspace.sqlite'),'PGHOST':'127.0.0.1','PGPORT':'1','PGPASSWORD':''});env.start();self.addCleanup(env.stop)
    def test_watchlist(self):
        store=WatchlistStore();self.assertEqual(store.lists(),[])
        lid=store.create('Test')['id'];key=('ita','2526',123,'Striker');eid=store.add(lid,key,'Player','Club',900)['id']
        self.assertIsNone(store.add(lid,key,'Other','Club',901))
        store.update(lid,eid,'High','Shortlisted','My notes');self.assertEqual(WatchlistStore().entries(lid)[0]['notes'],'My notes')
        self.assertEqual(store.lists()[0]['entry_count'],1);store.rename(lid,'Renamed')
        with self.assertRaises(UniqueViolation): store.create('renamed')
        store.delete(lid);self.assertEqual(store.entries(lid),[])
    def test_squad(self):
        store=SquadStore();p=new_plan();sid=store.create('Plan',p)['id'];row=SquadStore().get(sid);self.assertEqual(row['plan'],p)
        p['notes']='Test notes';self.assertEqual(store.save(sid,row['revision'],'Plan',p)['revision'],2)
        with self.assertRaises(ValueError): store.save(sid,1,'Plan',p)
        self.assertEqual(SquadStore().get(sid)['plan']['notes'],'Test notes');store.delete(sid,2);self.assertIsNone(store.get(sid))
    def test_saved_search(self):
        store=RecruitmentTemplateStore();s=next(iter(built_in_templates().values()));tid=store.create('Search',s)['id'];self.assertEqual(RecruitmentTemplateStore().lists()[0]['settings'],s)
        clone=store.duplicate(tid,'Copy')['id'];store.rename(tid,'Renamed');store.update_settings(clone,s)
        self.assertEqual(len(store.lists()),2);store.delete(clone);self.assertEqual(len(store.lists()),1)
    def test_initialize_idempotent(self):
        for store in (WatchlistStore(),SquadStore(),RecruitmentTemplateStore()): store.initialize();store.initialize();self.assertEqual(store.lists(),[])
