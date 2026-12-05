"""Offline contract tests plus an opt-in live PostgreSQL CRUD smoke test."""
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4
import pandas as pd
from src.scoutiq_watchlists import (
    WatchlistStore, validate_key, entry_key, compare_pair, find_profile, SCHEMA_FILE,
)
from src.scoutiq_watchlist_navigation import request_save, request_comparison, PENDING_SAVE, COMPARE_PAIR
from src.scoutiq_nine_role_navigation import apply_requested_navigation

AM = 'Attacking midfielder'
CM = 'Central midfielder'
A = ('ita','2526',123,AM)
B = ('ita','2425',123,AM)
C = ('ita','2526',123,CM)


class WatchlistContractTests(unittest.TestCase):
    def setUp(self):
        self.connect = MagicMock()
        self.conn = self.connect.return_value.__enter__.return_value
        self.cursor = self.conn.cursor.return_value.__enter__.return_value
        self.store = WatchlistStore(self.connect)

    def test_four_part_identity(self):
        self.assertEqual(validate_key(A),A)
        self.assertNotEqual(validate_key(A),validate_key(B))
        self.assertNotEqual(validate_key(A),validate_key(C))
        self.assertEqual(entry_key(dict(comp='ita',season='2526',player_id=123,position=AM)),A)
        for bad in (A[:3], ('ita','2526',0,AM), ('ita','2526',123,'Wide midfielder')):
            with self.assertRaises(ValueError): validate_key(bad)

    def test_compare_same_role_cross_season(self):
        self.assertEqual(compare_pair(A,B),(A,B))
        with self.assertRaises(ValueError): compare_pair(A,C)
        with self.assertRaises(ValueError): compare_pair(A,A)

    def test_exact_lookup_and_limited_minutes(self):
        rows=[dict(comp=k[0],season=k[1],player_id=k[2],position_group_observed=k[3],minutes=m)
              for k,m in [(A,627),(B,400),(C,800)]]
        df=pd.DataFrame(rows)
        self.assertEqual(find_profile(df,A).minutes,627)
        self.assertEqual(find_profile(df,B).minutes,400)
        self.assertEqual(find_profile(df,C).minutes,800)
        self.assertIsNone(find_profile(df,('ita','2526',123,'Winger')))
        with self.assertRaises(ValueError): find_profile(pd.concat([df,df]),A)

    def test_save_navigation_deferred(self):
        state={'nav':'Player profile'}
        request_save(state,A)
        self.assertEqual(state['nav'],'Player profile')
        self.assertEqual(state[PENDING_SAVE],A)
        apply_requested_navigation(state)
        self.assertEqual(state['nav'],'Watchlists')

    def test_compare_navigation_deferred(self):
        state={'nav':'Watchlists'}
        request_comparison(state,A,B)
        self.assertEqual(state['nav'],'Watchlists')
        self.assertEqual(state[COMPARE_PAIR],(A,B))
        apply_requested_navigation(state)
        self.assertEqual(state['nav'],'Player comparison')

    def test_schema_isolated_and_cascading(self):
        schema=SCHEMA_FILE.read_text()
        self.assertIn('CREATE SCHEMA IF NOT EXISTS scoutiq_recruitment',schema)
        self.assertIn('ON DELETE CASCADE',schema)
        self.assertIn('UNIQUE(watchlist_id, comp, season, player_id, position)',schema)
        self.assertNotIn('scoutiq.player_',schema)
        self.store.initialize()
        self.cursor.execute.assert_called_once_with(schema)

    def test_create_and_rename_parameterized(self):
        name="Scout's targets"
        self.cursor.fetchone.return_value={'id':1,'name':name}
        self.assertEqual(self.store.create(' '+name+' ')['name'],name)
        sql,params=self.cursor.execute.call_args.args
        self.assertIn('VALUES (%s)',sql)
        self.assertNotIn(name,sql)
        self.assertEqual(params,(name,))
        self.store.rename(1,'New list')
        self.assertEqual(self.cursor.execute.call_args.args[1],('New list',1))

    def test_duplicate_add_is_idempotent(self):
        self.cursor.fetchone.side_effect=[{'id':8},None]
        self.assertEqual(self.store.add(1,A,'Example','Club',627),{'id':8})
        self.assertIsNone(self.store.add(1,A,'Example','Club',627))
        sql,params=self.cursor.execute.call_args.args
        self.assertIn('ON CONFLICT (watchlist_id,comp,season,player_id,position) DO NOTHING',sql)
        self.assertEqual(params,(1,*A,'Example','Club',627))
        self.assertNotIn('DO UPDATE',sql)

    def test_notes_status_update_scoped_to_list(self):
        notes="Observed player's movement\nSecond half improved."
        self.cursor.rowcount=1
        self.assertEqual(self.store.update(1,8,'High','Further scouting',notes),1)
        sql,params=self.cursor.execute.call_args.args
        self.assertIn('WHERE watchlist_id=%s AND id=%s',sql)
        self.assertNotIn(notes,sql)
        self.assertEqual(params,('High','Further scouting',notes,1,8))

    def test_invalid_inputs_fail_before_database(self):
        for f in (lambda:self.store.create(' '),lambda:self.store.add(1,A,'A','B',0),
                  lambda:self.store.update(1,8,'Bad','Monitoring',''),
                  lambda:self.store.update(1,8,'High','Monitoring','x'*10001)):
            with self.assertRaises(ValueError): f()
        self.connect.assert_not_called()

    def test_remove_scoped_and_delete(self):
        self.cursor.rowcount=1
        self.assertEqual(self.store.remove(1,8),1)
        self.assertEqual(self.cursor.execute.call_args.args[1],(1,8))
        self.assertIn('WHERE watchlist_id=%s AND id=%s',self.cursor.execute.call_args.args[0])
        self.assertEqual(self.store.delete(1),1)
        self.assertEqual(self.cursor.execute.call_args.args[1],(1,))

    def test_reads_use_fresh_connections(self):
        self.cursor.fetchall.return_value=[]
        self.assertEqual(self.store.lists(),[])
        self.assertEqual(self.store.entries(1),[])
        self.assertEqual(self.connect.call_count,2)

    def test_app_has_all_save_routes_and_safe_navigation(self):
        text=(Path(__file__).resolve().parents[1]/'streamlit_app_v4.py').read_text(encoding='utf-8')
        for key in ('full_profile_watchlist','explorer_watchlist','search_reference_watchlist','search_candidate_watchlist','compare_left_watchlist','compare_right_watchlist'):
            self.assertIn(key,text)
        self.assertIn("if page == 'Watchlists':",text)
        self.assertNotIn("st.session_state['nav'] =",text)


@unittest.skipUnless(os.getenv('SCOUTIQ_WATCHLIST_DB_TEST')=='1','Opt-in local PostgreSQL test')
class WatchlistPostgresSmokeTest(unittest.TestCase):
    def test_live_crud_and_persistence(self):
        store=WatchlistStore()
        store.initialize()
        name=f'ScoutIQ integration test {uuid4().hex}'
        created=store.create(name)
        lid=created['id']
        try:
            self.assertEqual(store.rename(lid,name+' renamed')['name'],name+' renamed')
            first=store.add(lid,A,'Synthetic player','Synthetic club',627)
            self.assertIsNone(store.add(lid,A,'Synthetic player','Synthetic club',627))
            other=store.add(lid,B,'Synthetic player','Synthetic club',400)
            self.assertIsNotNone(store.add(lid,C,'Synthetic player','Synthetic club',800))
            self.assertEqual(store.update(lid,first['id'],'High','Shortlisted','Test notes'),1)
            # A new store opens new DB connections; verifies persistence across store instances.
            rows=WatchlistStore().entries(lid)
            self.assertEqual(len(rows),3)
            saved=next(r for r in rows if r['id']==first['id'])
            self.assertEqual(saved['notes'],'Test notes')
            self.assertEqual(saved['priority'],'High')
            self.assertEqual(saved['status'],'Shortlisted')
            self.assertEqual(entry_key(saved),A)
            self.assertEqual(store.remove(lid,other['id']),1)
            self.assertEqual(len(store.entries(lid)),2)
        finally:
            store.delete(lid)
        self.assertEqual(store.entries(lid),[])
        self.assertFalse(any(r['id']==lid for r in store.lists()))


if __name__=='__main__': unittest.main()
