import os
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
from src.scoutiq_workspace import connect_workspace, raw_workspace, UniqueViolation
from scripts.migrate_recruitment_workspace import import_rows

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.sqlite'
        self.env=patch.dict(os.environ,{'SCOUTIQ_WORKSPACE_DB':str(self.path)});self.env.start();self.addCleanup(self.env.stop)
    def runsql(self,sql,args=(),fetch=None):
        with connect_workspace() as conn:
            with conn.cursor() as cur:
                cur.execute(sql,args)
                return cur.fetchone() if fetch=='one' else cur.fetchall() if fetch=='all' else cur.rowcount
    def addlist(self):
        return self.runsql('INSERT INTO scoutiq_recruitment.watchlists(name) VALUES (%s) RETURNING id,name',('List',),'one')['id']
    def test_first_use(self):
        self.assertFalse(self.path.exists());self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.watchlists',fetch='all'),[]);self.assertTrue(self.path.exists())
    def test_watchlist_crud_and_duplicate(self):
        lid=self.addlist();key=(lid,'ita','2526',123,'Striker','Player','Club',900)
        sql='INSERT INTO scoutiq_recruitment.entries(watchlist_id,comp,season,player_id,position,player_name,last_team,minutes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (watchlist_id,comp,season,player_id,position) DO NOTHING RETURNING id'
        eid=self.runsql(sql,key,'one')['id'];self.assertIsNone(self.runsql(sql,key,'one'))
        self.assertEqual(self.runsql('UPDATE scoutiq_recruitment.entries SET priority=%s,status=%s,notes=%s,updated_at=now() WHERE watchlist_id=%s AND id=%s',('High','Shortlisted',"notes'; --",lid,eid)),1)
        row=self.runsql('SELECT * FROM scoutiq_recruitment.entries WHERE watchlist_id=%s',(lid,),'one');self.assertEqual(row['notes'],"notes'; --");self.assertEqual(row['priority'],'High')
        self.runsql('DELETE FROM scoutiq_recruitment.watchlists WHERE id=%s',(lid,));self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.entries',fetch='all'),[])
    def test_unique_name(self):
        self.addlist()
        with self.assertRaises(UniqueViolation): self.runsql('INSERT INTO scoutiq_recruitment.watchlists(name) VALUES (%s)',('LIST',))
    def test_shadow_json_and_revision(self):
        sid=self.runsql('INSERT INTO scoutiq_recruitment.shadow_squads(name,plan) VALUES (%s,%s::jsonb) RETURNING id',('Plan','{"a":1}'),'one')['id']
        self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.shadow_squads WHERE id=%s',(sid,),'one')['plan'],{'a':1})
        sql='UPDATE scoutiq_recruitment.shadow_squads SET name=%s,plan=%s::jsonb,revision=revision+1,updated_at=now() WHERE id=%s AND revision=%s RETURNING revision'
        self.assertEqual(self.runsql(sql,('Plan','{"a":2}',sid,1),'one'),{'revision':2});self.assertIsNone(self.runsql(sql,('Plan','{}',sid,1),'one'))
    def test_template_duplicate(self):
        tid=self.runsql('INSERT INTO scoutiq_recruitment.search_templates(name,settings) VALUES (%s,%s::jsonb) RETURNING id,name',('Original','{"version":1}'),'one')['id']
        self.runsql('INSERT INTO scoutiq_recruitment.search_templates(name,settings) SELECT %s,settings FROM scoutiq_recruitment.search_templates WHERE id=%s RETURNING id,name',('Copy',tid),'one')
        rows=self.runsql('SELECT * FROM scoutiq_recruitment.search_templates ORDER BY lower(name)',fetch='all');self.assertEqual([r['settings'] for r in rows],[{'version':1},{'version':1}])
    def test_rollback(self):
        with self.assertRaises(RuntimeError):
            with connect_workspace() as conn:
                with conn.cursor() as cur: cur.execute('INSERT INTO scoutiq_recruitment.watchlists(name) VALUES (%s)',('Rollback',));raise RuntimeError('test')
        self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.watchlists',fetch='all'),[])
    def snapshot(self):
        d=datetime.now(timezone.utc);common=dict(created_at=d,updated_at=d)
        return {'watchlists':[dict(id=10,name='Old',**common)],'entries':[dict(id=30,watchlist_id=10,comp='ita',season='2526',player_id=1,position='Striker',player_name='Player',last_team='Club',minutes=90,priority='Normal',status='Monitoring',notes='old notes',**common)],'shadow_squads':[dict(id=5,name='Squad',plan={'a':1},revision=3,**common)],'search_templates':[dict(id=2,name='Search',settings={'version':1},**common)]}
    def test_migration_preserves_ids_notes_and_json(self):
        self.assertEqual(import_rows(self.path,self.snapshot()),dict(watchlists=1,entries=1,shadow_squads=1,search_templates=1))
        self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.entries',fetch='one')['notes'],'old notes')
        self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.shadow_squads',fetch='one')['revision'],3)
        self.assertGreater(self.addlist(),10)
        with self.assertRaises(ValueError): import_rows(self.path,self.snapshot())
    def test_migration_refuses_nonempty(self):
        self.addlist()
        with self.assertRaises(ValueError): import_rows(self.path,self.snapshot())
        self.assertEqual(len(self.runsql('SELECT * FROM scoutiq_recruitment.watchlists',fetch='all')),1)
    def test_migration_atomic_foreign_key_failure(self):
        s=self.snapshot();s['entries'][0]['watchlist_id']=999
        with self.assertRaises(sqlite3.IntegrityError): import_rows(self.path,s)
        self.assertEqual(self.runsql('SELECT * FROM scoutiq_recruitment.watchlists',fetch='all'),[])
        self.assertEqual(import_rows(self.path,self.snapshot())['entries'],1)
    def test_unrelated_db_untouched(self):
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute('CREATE TABLE unrelated(a)')
        with self.assertRaises(RuntimeError): self.addlist()
        with closing(sqlite3.connect(self.path)) as c:
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='watchlists'").fetchone())
    def test_wrong_version(self):
        self.addlist()
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute("UPDATE workspace_meta SET v='99' WHERE k='schema_version'")
        with self.assertRaises(RuntimeError): self.addlist()

if __name__=='__main__': unittest.main()
