import copy
import json
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, MagicMock, patch
import pandas as pd
from src.scoutiq_recruitment_templates import (MODES, ROLES, capture_settings, validate_settings,
    with_policy, resolve_settings, widget_values, built_in_templates, RecruitmentTemplateStore)
from src.scoutiq_criteria_search import Criterion
from src.scoutiq_recruitment_weights import Preference
from src.scoutiq_nine_role_similarity import ROLE,RKEY
from src.scoutiq_weighted_search import search_profiles


def sample(mode=MODES[2]):
    return capture_settings(role='Central midfielder',season='2425',leagues=['ita'],min_minutes=450,max_age=23,
        exclude_ended=True,distinct_players=False,top_k=50,mode=mode,
        criteria=[] if mode==MODES[0] else [Criterion('progressive_passes_p90','highest',70)],
        preferences=[Preference('ball_recoveries_p90','target',8,60,90),Preference('progressive_passes_p90','highest',3)] if mode==MODES[2] else [],
        metric='progressive_passes_p90',direction='lowest',rank_by_fit=mode==MODES[1])


class SettingsTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for season,year in [('2425',2024),('2526',2025)]:
            for i in range(1,21):
                rows.append(dict(comp='ita' if i%2 else 'eng',season=season,season_start=year,player_id=i,
                    **{ROLE:'Central midfielder'},minutes=900,progressive_passes=i*10,ball_recoveries=(21-i)*10,age_accepted=22))
        self.profiles=pd.DataFrame(rows); self.raw=self.profiles.set_index(RKEY)
    def test_all_modes_roundtrip(self):
        for mode in MODES:
            s=sample(mode); self.assertEqual(s,validate_settings(json.loads(json.dumps(s))))
    def test_copy_not_mutated(self):
        s=sample(); c=validate_settings(s); c['preferences'][0]['weight']=1; self.assertEqual(s['preferences'][0]['weight'],8)
    def test_fixed_season(self):
        s,y=resolve_settings(sample(),self.profiles,self.raw); self.assertEqual((s['season'],y),('2425',2024))
    def test_latest_season(self):
        template=with_policy(sample(),'latest'); s,y=resolve_settings(template,self.profiles,self.raw)
        self.assertIsNone(template['season']); self.assertEqual((s['season'],y),('2526',2025)); self.assertEqual(s['leagues'],['ita'])
    def test_latest_role_specific(self):
        other=self.profiles.iloc[[0]].copy(); other['season']='2627'; other['season_start']=2026; other[ROLE]='Striker'
        p=pd.concat([self.profiles,other]); r=p.set_index(RKEY)
        s,y=resolve_settings(with_policy(sample(),'latest'),p,r); self.assertEqual(y,2025)
    def test_empty_leagues_not_all(self):
        s=sample(); s['leagues']=[]; r,y=resolve_settings(s,self.profiles,self.raw); self.assertEqual(widget_values(r,y)['criteria_leagues'],[])
    def test_all_leagues_resolve(self):
        s=sample(); s['leagues']=None; r,y=resolve_settings(s,self.profiles,self.raw); self.assertEqual(r['leagues'],['eng','ita'])
    def test_missing_season_league_role_or_metric(self):
        for change in [dict(season='9999'),dict(leagues=['missing']),dict(role='Striker'),dict(metric='xa_p90')]:
            s=dict(sample(),**change)
            with self.assertRaises(ValueError): resolve_settings(s,self.profiles,self.raw)
    def test_ambiguous_year_rejected(self):
        p=self.profiles.copy(); p.loc[0,'season']='other'
        with self.assertRaises(ValueError): resolve_settings(sample(),p,p.set_index(RKEY))
    def test_invalid_schema(self):
        for change in [dict(version=2),dict(version=True),dict(min_minutes=0),dict(max_age=51),dict(top_k=30),dict(exclude_ended=1),dict(leagues=['ita','ita']),dict(direction='bad'),dict(extra=True),dict(rank_by_fit=True),dict(metric='saves_p90')]:
            with self.subTest(change=change),self.assertRaises(ValueError): validate_settings(dict(sample(),**change))
    def test_invalid_preferences(self):
        for change in [dict(weight=0),dict(weight=11),dict(weight=float('nan')),dict(low=95,high=90),dict(direction='bad')]:
            s=sample(); s['preferences'][0].update(change)
            with self.assertRaises(ValueError): validate_settings(s)
        s=sample(); s['preferences'].append(copy.deepcopy(s['preferences'][0]))
        with self.assertRaises(ValueError): validate_settings(s)
    def test_invalid_modes(self):
        for s in [dict(sample(),mode=MODES[0]),dict(sample(),mode=MODES[1]),dict(sample(),preferences=[]),dict(sample(MODES[1]),criteria=[])]:
            with self.assertRaises(ValueError): validate_settings(s)
    def test_widget_exact_keys(self):
        s,y=resolve_settings(sample(),self.profiles,self.raw); w=widget_values(s,y); ctx='Central midfielder_2425'
        self.assertEqual(w['criteria_role'],'Central midfielder'); self.assertEqual(w['criteria_year'],2024)
        self.assertEqual(w['criteria_age'],23); self.assertTrue(w['criteria_age_enabled']); self.assertFalse(w['criteria_distinct'])
        self.assertEqual(w['weighted_required_count'],1); self.assertEqual(w[f'criterion_pct_{ctx}_0'],70)
        self.assertEqual(w[f'weighted_count_{ctx}'],2); self.assertEqual(w[f'weighted_importance_{ctx}_0'],8)
        self.assertEqual(w[f'weighted_range_{ctx}_0'],(60,90)); self.assertEqual(w[f'weighted_direction_{ctx}_0_ball_recoveries_p90'],'target')
        self.assertEqual(w[f'criteria_rank_direction_{ctx}_progressive_passes_p90'],'lowest'); self.assertIsNone(w['criteria_result'])
    def test_criteria_fit_keys(self):
        w=widget_values(sample(MODES[1]),2024); self.assertEqual(w['criteria_count'],1); self.assertEqual(w['criteria_order'],'Mean directional percentile')
        self.assertNotIn('weighted_required_count',w)
    def test_age_disabled(self):
        w=widget_values(dict(sample(),max_age=None),2024); self.assertFalse(w['criteria_age_enabled'])
    def test_presets_cover_nine_roles_and_are_fresh(self):
        p=built_in_templates(); self.assertEqual(len(p),9); self.assertEqual({v['role'] for v in p.values()},set(ROLES))
        for s in p.values(): self.assertEqual(s['season_policy'],'latest'); self.assertIsNone(s['leagues']); validate_settings(s)
        first=next(iter(p)); p[first]['preferences'][0]['weight']=1; self.assertNotEqual(p[first],built_in_templates()[first])
    def test_exact_ranking_reproduction(self):
        for mode in MODES:
            s=sample(mode); restored,_=resolve_settings(json.loads(json.dumps(s)),self.profiles,self.raw)
            def run(x):
                args={k:x[k] for k in ('role','season','leagues','min_minutes','max_age','exclude_ended','distinct_players','top_k','metric','direction','rank_by_fit')}
                return search_profiles(self.raw,self.profiles,**args,criteria=[Criterion(**c) for c in x['criteria']],preferences=[Preference(**p) for p in x['preferences']])
            a,aa=run(s); b,bb=run(restored); self.assertFalse(a.empty); pd.testing.assert_frame_equal(a,b); self.assertEqual(aa,bb)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store=RecruitmentTemplateStore(); self.store._run=Mock(return_value={'id':1,'name':'Test'})
    def test_create_parameterized_json(self):
        self.store.create("Test'; DROP TABLE x;--",sample()); sql,args,fetch=self.store._run.call_args.args
        self.assertIn('%s::jsonb',sql); self.assertNotIn('DROP TABLE',sql); self.assertEqual(json.loads(args[1]),sample()); self.assertEqual(fetch,'one')
    def test_update_settings(self):
        self.store.update_settings(7,sample()); sql,args,fetch=self.store._run.call_args.args; self.assertEqual(args[1],7); self.assertEqual(json.loads(args[0]),sample()); self.assertIn('WHERE id=%s',sql)
    def test_rename_duplicate_delete(self):
        self.store.rename(7,'New'); self.assertEqual(self.store._run.call_args.args[1],('New',7))
        self.store.duplicate(7,'Copy'); self.assertIn('SELECT %s,settings',self.store._run.call_args.args[0]); self.assertEqual(self.store._run.call_args.args[1],('Copy',7))
        self.store.delete(7); self.assertEqual(self.store._run.call_args.args[1],(7,))
    def test_validation_before_database(self):
        with self.assertRaises(ValueError): self.store.create(' ',sample())
        with self.assertRaises(ValueError): self.store.update_settings(0,sample())
        with self.assertRaises(ValueError): self.store.create('Valid',dict(sample(),version=99))
        self.store._run.assert_not_called()
    def test_schema_isolated(self):
        conn=MagicMock(); self.store.connect=Mock(return_value=conn)
        self.store.initialize(); cur=conn.__enter__.return_value.cursor.return_value.__enter__.return_value
        args=cur.execute.call_args.args; self.assertEqual(len(args),1); sql=args[0]
        self.assertIn('CREATE TABLE IF NOT EXISTS scoutiq_recruitment.search_templates',sql); self.assertNotIn('DROP ',sql.upper()); self.assertNotIn('scoutiq.',sql)
    def test_list(self):
        self.store.lists(); self.assertEqual(self.store._run.call_args.kwargs['fetch'],'all')

class CallbackTests(unittest.TestCase):
    def setUp(self):
        self.st=SimpleNamespace(session_state={})
        path=Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_templates_ui.py'
        spec=importlib.util.spec_from_file_location('_test_recruitment_templates_ui',path)
        self.ui=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'streamlit':self.st}): spec.loader.exec_module(self.ui)
        self.store=Mock()
    def test_load_applies_only_after_validation(self):
        fixture=SettingsTests(); fixture.setUp()
        self.st.session_state['criteria_mins']=900
        self.ui._load(dict(sample(),season='missing'),fixture.profiles,fixture.raw)
        self.assertEqual(self.st.session_state['criteria_mins'],900)
        self.assertEqual(self.st.session_state[self.ui.FLASH][0],'warning')
        self.ui._load(sample(),fixture.profiles,fixture.raw)
        self.assertEqual(self.st.session_state['criteria_mins'],450)
        self.assertEqual(self.st.session_state['weighted_range_Central midfielder_2425_0'],(60,90))
        self.assertEqual(self.st.session_state[self.ui.FLASH][0],'success')
    def test_save_current_and_latest_policy(self):
        self.st.session_state.update({self.ui.PREFIX+'save_name':'Test',self.ui.PREFIX+'save_policy':'latest'})
        self.ui._save(self.store,sample()); name,settings=self.store.create.call_args.args
        self.assertEqual(name,'Test'); self.assertIsNone(settings['season']); self.assertEqual(settings['season_policy'],'latest')
    def test_delete_and_update_confirmation_scoped_to_id(self):
        self.st.session_state[self.ui.PREFIX+'confirm_delete_1']=True
        self.st.session_state[self.ui.PREFIX+'confirm_update_1']=True
        self.ui._delete(self.store,2); self.store.delete.assert_not_called()
        self.ui._save(self.store,sample(),2); self.store.update_settings.assert_not_called()
        self.ui._delete(self.store,1); self.store.delete.assert_called_once_with(1)
        self.ui._save(self.store,sample(),1); self.store.update_settings.assert_called_once_with(1,sample())
        self.assertFalse(self.st.session_state[self.ui.PREFIX+'confirm_delete_1']); self.assertFalse(self.st.session_state[self.ui.PREFIX+'confirm_update_1'])
    def test_duplicate_name_and_connection_error_sanitized(self):
        class Duplicate(Exception): sqlstate='23505'
        self.store.create.side_effect=Duplicate('private db details')
        self.ui._save(self.store,sample()); self.assertIn('already exists',self.st.session_state[self.ui.FLASH][1])
        self.store.create.side_effect=RuntimeError('private db details')
        self.ui._save(self.store,sample()); self.assertNotIn('private db details',self.st.session_state[self.ui.FLASH][1])

if __name__=='__main__': unittest.main()
