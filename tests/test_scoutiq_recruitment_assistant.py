import copy
import unittest
from unittest.mock import Mock
from src.scoutiq_recruitment_assistant import ROLES, offline_plan, validate_plan, run_plan, ALIASES, EXTRA, GROUPS
from install_recruitment_assistant import patch

SEASONS=['2526','2425']
LEAGUES={'ita':'Serie A','eng':'Premier League'}
METRICS={'progressive_passes_p90':'Progressive passes','key_passes_p90':'Key passes','tackles_won_p90':'Tackles won','npxg_p90':'Non-penalty xG','xg_p90':'xG','goals_p90':'Goals','dispossessed_p90':'Dispossessions','saves_p90':'Saves','pass_accuracy_pct_benchmark':'Pass accuracy'}

def parse(query): return offline_plan(query,ROLES,SEASONS,LEAGUES,METRICS)

def check(plan): return validate_plan(plan,ROLES,SEASONS,LEAGUES,METRICS)

def sample(): return parse('Central midfielder under 23 in Serie A 2025/26 with excellent progressive passing and top 20% key passes, at least 1,500 minutes.')

APP="""from src.scoutiq_criteria_ui import recruitment_criteria_page
page = st.sidebar.radio('Navigation', ['Recruitment search','Visual analysis', 'Shadow squads'])
if True:
    if False:
        load_raw.clear()
    if page in ('Recruitment search','Visual analysis', 'Shadow squads'):
        raw = raw_for_ui()
    if page == 'Recruitment search':
        recruitment_criteria_page(profiles, raw, open_profile, save_profile_button)
    if page == 'Shadow squads':
        shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)
"""

class AssistantTests(unittest.TestCase):
    def test_under_age_season_league_minutes(self):
        p=sample(); self.assertEqual((p['role'],p['season'],p['leagues'],p['max_age'],p['min_minutes']),('Central midfielder','2526',['ita'],22,1500))
    def test_preference_and_hard_constraint(self):
        p=sample(); self.assertEqual(p['features'][0],dict(metric='progressive_passes_p90',direction='highest',weight=3,required_percent=20)); self.assertEqual(p['features'][1]['required_percent'],20)
    def test_multiple_positions_require_selection(self):
        self.assertIsNone(parse('central midfielder or winger with progressive passing')['role'])
    def test_unknown_age_and_default_minutes(self):
        p=parse('striker with goals'); self.assertIsNone(p['max_age']); self.assertEqual(p['min_minutes'],900); self.assertIsNone(p['season'])
    def test_longer_alias_precedes_xg(self):
        self.assertEqual([f['metric'] for f in parse('striker non-penalty xG')['features']],['npxg_p90'])
    def test_unsupported_and_proxy_warnings(self):
        p=parse('central midfielder with pace and defensive contribution, left-footed'); self.assertTrue(any('pace' in w for w in p['warnings'])); self.assertTrue(any('proxy' in w or 'proxies' in w for w in p['warnings']))
    def test_lower_is_not_higher(self):
        self.assertEqual(parse('winger with few dispossessions')['features'][0]['direction'],'lowest')
    def test_strict_minutes(self):
        self.assertEqual(parse('striker over 1500 minutes')['min_minutes'],1501)
    def test_bottom_percent(self):
        f=parse('striker in bottom 20% dispossessions')['features'][0]; self.assertEqual((f['direction'],f['required_percent']),('lowest',20))
    def test_reject_unknown_role(self):
        p=sample(); p['role']='False nine'; self.assertRaises(ValueError,check,p)
    def test_reject_unknown_metric(self):
        p=sample(); p['features'][0]['metric']='sprint_speed'; self.assertRaises(ValueError,check,p)
    def test_reject_duplicate_metric(self):
        p=sample(); p['features'].append(copy.deepcopy(p['features'][0])); self.assertRaises(ValueError,check,p)
    def test_reject_unknown_comp(self):
        p=sample(); p['leagues']=['fake']; self.assertRaises(ValueError,check,p)
    def test_reject_bool_age(self):
        p=sample(); p['max_age']=True; self.assertRaises(ValueError,check,p)
    def test_reject_nan_weight(self):
        p=sample(); p['features'][0]['weight']=float('nan'); self.assertRaises(ValueError,check,p)
    def test_reject_extra_fields(self):
        p=sample(); p['sql']='SELECT *'; self.assertRaises(ValueError,check,p)
    def test_reject_out_of_range_percent(self):
        p=sample(); p['features'][0]['required_percent']=101; self.assertRaises(ValueError,check,p)
    def test_offline_followup_preserves_settings(self):
        p=sample(); f=offline_plan('Increase minimum minutes to 1800 and include Premier League',ROLES,SEASONS,LEAGUES,METRICS,previous=p)
        self.assertEqual(f['min_minutes'],1800); self.assertEqual(f['leagues'],['ita','eng']); self.assertEqual(f['role'],p['role']); self.assertEqual(f['season'],p['season']); self.assertEqual(f['features'],p['features']); self.assertEqual(p['min_minutes'],1500)
    def test_offline_followup_remove_metric(self):
        p=offline_plan('remove key passes',ROLES,SEASONS,LEAGUES,METRICS,previous=sample()); self.assertEqual([f['metric'] for f in p['features']],['progressive_passes_p90'])
    def test_offline_followup_change_weight_threshold(self):
        p=offline_plan('prioritise key passes',ROLES,SEASONS,LEAGUES,METRICS,previous=sample()); self.assertEqual(p['features'][1]['weight'],3); self.assertEqual(p['features'][1]['required_percent'],20)
        q=offline_plan('top 10% key passes',ROLES,SEASONS,LEAGUES,METRICS,previous=p); self.assertEqual(q['features'][1]['required_percent'],10); self.assertEqual(q['features'][1]['weight'],3)
    def test_no_network_required(self):
        from unittest.mock import patch as mock_patch
        with mock_patch('socket.socket',side_effect=AssertionError('network attempted')), mock_patch('urllib.request.urlopen',side_effect=AssertionError('network attempted')):
            self.assertEqual(sample()['role'],'Central midfielder')
            self.assertEqual(offline_plan('no age limit',ROLES,SEASONS,LEAGUES,METRICS,previous=sample())['max_age'],None)
    def test_football_proxy_bundle(self):
        p=parse('young ball-playing defender with progressive passing'); self.assertEqual(p['role'],'Centre-back'); self.assertEqual(p['max_age'],23); self.assertEqual([f['metric'] for f in p['features']],['progressive_passes_p90','pass_accuracy_pct_benchmark'])
    def test_false_nine_is_proxy_not_tactical_claim(self):
        p=parse('false nine'); self.assertEqual(p['role'],'Striker'); self.assertTrue(any('proxies' in w for w in p['warnings']))
    def test_age_comma_and_minutes_shorthand(self):
        p=parse('striker under 23, 2025/26, 2500 minutes'); self.assertEqual((p['max_age'],p['season'],p['min_minutes']),(22,'2526',2500))
    def test_max_minutes_not_minimum(self):
        for q in ('striker under 20 minutes','striker maximum 30 minutes','striker at most 20 minutes'):
            p=parse(q); self.assertIsNone(p['max_age']); self.assertEqual(p['min_minutes'],900); self.assertTrue(any('Maximum playing time' in w for w in p['warnings']))
    def test_minutes_not_season_code(self):
        self.assertIsNone(parse('striker at least 2526 minutes')['season'])
    def test_latest_recorded_not_live_season(self):
        self.assertEqual(parse('striker latest recorded season')['season'],'2526'); self.assertIsNone(parse('striker this season')['season'])
    def test_unknown_season_not_reused(self):
        p=offline_plan('switch to 2026/27',ROLES,SEASONS,LEAGUES,METRICS,previous=sample()); self.assertIsNone(p['season'])
    def test_no_invented_competition(self):
        p=parse('striker Bundesliga'); self.assertEqual(p['leagues'],[]); self.assertTrue(any('not available' in w for w in p['warnings']))
    def test_alias_leagues(self):
        self.assertEqual(parse('striker EPL')['leagues'],['eng'])
    def test_exclude_last_league_protected(self):
        p=offline_plan('remove Serie A',ROLES,SEASONS,LEAGUES,METRICS,previous=sample()); self.assertEqual(p['leagues'],['ita']); self.assertTrue(any('no candidate leagues' in w for w in p['warnings']))
    def test_explicit_clear_leagues(self):
        p=offline_plan('all leagues',ROLES,SEASONS,LEAGUES,METRICS,previous=sample()); self.assertEqual(p['leagues'],[])
    def test_negation_not_positive_preference(self):
        self.assertEqual(parse('striker with no high goals')['features'],[])
    def test_group_threshold_needs_manual_review(self):
        p=parse('centre-back top 20% ball playing'); self.assertTrue(all(f['required_percent']==20 for f in p['features'])); self.assertTrue(any('ambiguous' in w for w in p['warnings']))
    def test_absolute_threshold_flagged(self):
        p=parse('striker with at least 2 goals'); self.assertTrue(any('Absolute statistical thresholds' in w for w in p['warnings']))
    def test_typo_tolerance(self):
        p=parse('striekr with goals'); self.assertEqual(p['role'],'Striker'); self.assertTrue(any('spelling correction' in w for w in p['warnings']))
    def test_unrecognized_followup_does_not_reset_filters(self):
        p=sample(); q=offline_plan('something different',ROLES,SEASONS,LEAGUES,METRICS,previous=p); self.assertEqual({k:v for k,v in p.items() if k!='warnings'},{k:v for k,v in q.items() if k!='warnings'}); self.assertTrue(any('No supported change' in w for w in q['warnings']))
    def test_i_am_not_attacking_midfielder(self):
        self.assertEqual(parse('I am looking for a striker with goals')['role'],'Striker')
    def test_invalid_empty_query(self):
        self.assertRaises(ValueError,parse,'  ')
    def test_unsupported_min_age(self):
        p=parse('striker minimum age 25'); self.assertIsNone(p['max_age']); self.assertTrue(any('Minimum age' in w for w in p['warnings']))
    def test_max_eight_metrics(self):
        m={m:m for m in set(ALIASES)|set(EXTRA)|{m for ms in GROUPS.values() for m in ms}}
        p=offline_plan('striker goals, assists, xg, xa, key passes, shots, interceptions, ball recoveries, clearances, yellow cards',ROLES,SEASONS,LEAGUES,m); self.assertEqual(len(p['features']),8); self.assertTrue(any('eight metrics' in w for w in p['warnings']))
    def test_offline_ui_no_ollama_import(self):
        from pathlib import Path
        s=(Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_assistant_ui.py').read_text(encoding='utf-8')
        self.assertNotIn('ollama_plan',s); self.assertNotIn('Local Ollama',s); self.assertIn('previous=prior if follow else None',s)
    def test_engine_parameters_exact(self):
        p=sample(); search=Mock(return_value=('results','audit')); c=lambda *x:x; pref=lambda *x:x
        self.assertEqual(run_plan(p,'raw','profiles',METRICS,search=search,criterion=c,preference=pref),('results','audit'))
        kw=search.call_args.kwargs; self.assertEqual(kw['criteria'],(('progressive_passes_p90','highest',20),('key_passes_p90','highest',20))); self.assertEqual(kw['preferences'],(('progressive_passes_p90','highest',3),('key_passes_p90','highest',1))); self.assertEqual(kw['max_age'],22); self.assertEqual(kw['leagues'],['ita']); self.assertTrue(kw['distinct_players']); self.assertTrue(kw['exclude_ended'])
    def test_unavailable_metric_never_reaches_engine(self):
        search=Mock(); self.assertRaises(ValueError,run_plan,sample(),'raw','profiles',[],search=search,criterion=tuple,preference=tuple); search.assert_not_called()
    def test_incomplete_plan_never_reaches_engine(self):
        p=sample(); p['role']=None; search=Mock(); self.assertRaises(ValueError,run_plan,p,'raw','profiles',METRICS,search=search,criterion=tuple,preference=tuple); search.assert_not_called()
    def test_real_engine_on_synthetic_data_when_available(self):
        try:
            import pandas as pd
            from src.scoutiq_nine_role_similarity import ROLE,RKEY
            from src.scoutiq_weighted_search import search_profiles
            from src.scoutiq_criteria_search import Criterion
            from src.scoutiq_recruitment_weights import Preference
        except ImportError as e:
            if e.name and (e.name.startswith('src.') or e.name=='pandas'):
                self.skipTest('Full local ScoutIQ checkout unavailable')
            raise
        rows=[{'comp':'ita','season':'2526','player_id':i,ROLE:'Central midfielder','minutes':1500,'age_accepted':21,'recruitment_excluded':False} for i in range(1,21)]
        profiles=pd.DataFrame(rows)
        raw=profiles.set_index(RKEY)[['minutes']].copy()
        raw['progressive_passes']=list(range(1,21)); raw['key_passes']=list(range(1,21))
        p=sample(); results,audit=run_plan(p,raw,profiles,METRICS,search=search_profiles,criterion=Criterion,preference=Preference)
        self.assertEqual(results.player_id.tolist(),[20,19,18,17]); self.assertEqual(audit['required_matches'],4)
        self.assertTrue(results.weighted_fit.between(0,100).all())
    def test_installer_idempotent(self):
        new=patch(APP); self.assertEqual(new.count("'Natural-language recruitment'"),3); self.assertIn('assistant_page(profiles, raw, open_profile, save_profile_button)',new); self.assertEqual(patch(new),new)
    def test_installer_rejects_partial(self):
        self.assertRaises(ValueError,patch,APP.replace('recruitment_criteria_page\n','recruitment_criteria_page\nfrom src.scoutiq_recruitment_assistant_ui import assistant_page\n'))
    def test_installer_rejects_wrong_branch(self):
        self.assertRaises(ValueError,patch,APP.replace('shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)','pass'))

if __name__=='__main__': unittest.main()
