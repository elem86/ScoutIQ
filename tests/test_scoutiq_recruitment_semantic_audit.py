"""Audit complete registry directions and cross-feature semantics, not only aliases."""
import unittest
from unittest.mock import Mock,patch
from test_scoutiq_recruitment_full_vocabulary import parse,CANONICAL,GK,METRICS
from src.scoutiq_recruitment_assistant import GROUPS,DEFAULT_LOW,ADVERSE_CONCEPTS,run_plan
from src.scoutiq_recruitment_semantics import default_direction


def mapping(q,previous=None):
    return {f['metric']:(f['direction'],f['required_percent']) for f in parse(q,previous=previous)['features']}

P='pass_accuracy_pct_benchmark'; L='long_ball_accuracy_pct_benchmark'; C='cross_accuracy_pct_benchmark'; T='through_ball_accuracy_pct_benchmark'; A='aerial_success_pct_benchmark'; D='dribble_success_pct_benchmark'; TK='tackle_success_pct_benchmark'; S='shot_on_target_pct_benchmark'
LOSS={'dispossessed_p90','miscontrols_p90'}
class SemanticAudit(unittest.TestCase):
    def test_registry_direction_audit(self):
        # Independent expected set from the existing metric registry's lower labels,
        # plus contextual volume metrics for adverse outcomes (missed chances).
        negative={'big_chances_missed_p90','dispossessed_p90','miscontrols_p90','dribbled_past_p90','fouls_committed_p90','yellow_cards_p90','red_cards_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90','claims_failed_p90'}
        self.assertEqual(DEFAULT_LOW,negative)
        for m,term in CANONICAL.items():
            role='goalkeeper' if m in GK else 'central midfielder'
            for modifier,expected in [('', 'lowest' if m in negative else 'highest'),('good ', 'lowest' if m in negative else 'highest'),('high ','highest'),('low ','lowest'),('top 10% ','highest'),('bottom 15% ','lowest')]:
                with self.subTest(metric=m,modifier=modifier):
                    self.assertEqual(mapping(role+' with '+modifier+term),{m:(expected,10 if modifier.startswith('top') else 15 if modifier.startswith('bottom') else 20)})
    def test_all_proxy_bundles_semantics(self):
        for phrase,metrics in GROUPS.items():
            role='goalkeeper' if any(m in GK for m in metrics) else 'central midfielder'
            for qualifier in ('','good ','high ','low '):
                with self.subTest(concept=phrase,qualifier=qualifier):
                    # A high positive concept favors good outcomes; high adverse concept favors bad outcomes.
                    reverse=qualifier=='high ' and phrase in ADVERSE_CONCEPTS or qualifier=='low ' and phrase not in ADVERSE_CONCEPTS
                    expected={m:('lowest' if (m in DEFAULT_LOW)!=reverse else 'highest',20) for m in metrics}
                    self.assertEqual(mapping(role+' with '+qualifier+phrase),expected)
    def test_user_exact_and_clarification(self):
        q='A good midfielder who sits in front of the defence with high long ball and passing accuracy and also high ball retention.'
        p=parse(q); self.assertEqual(p['role'],'Defensive midfielder')
        self.assertEqual(mapping(q),{L:('highest',20),P:('highest',20),**{m:('lowest',20) for m in LOSS}})
        self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
        f=parse('also good defensively',previous=p)
        self.assertEqual(f['role'],'Defensive midfielder');self.assertEqual(len(f['features']),7)
        self.assertEqual({x['metric'] for x in f['features']}-set(mapping(q)),{'interceptions_p90','tackles_won_p90','ball_recoveries_p90'})
    def test_coordinated_measurements(self):
        for text,metrics in [('long ball and passing accuracy',[L,P]),('passing, crossing and long ball accuracy',[P,C,L]),('accurate passing and crosses',[P,C]),('aerial and tackle win rate',[A,TK]),('dribbling and tackling success rate',[D,TK]),('through ball and long pass accuracy',[T,L]),('passing and shooting accuracy',[P,S]),('precise long passes and through balls',[L,T])]:
            with self.subTest(text=text):
                self.assertEqual(mapping('central midfielder with high '+text),{m:('highest',20) for m in metrics})
                self.assertEqual(mapping('central midfielder with low '+text),{m:('lowest',20) for m in metrics})
        self.assertEqual(mapping('central midfielder with top 10% long ball and passing accuracy'),{L:('highest',10),P:('highest',10)})
    def test_shared_card_noun(self):
        self.assertEqual(mapping('central midfielder with few yellow and red cards'),{'yellow_cards_p90':('lowest',20),'red_cards_p90':('lowest',20)})
    def test_retention_and_adverse_wording(self):
        for term in ('ball retention','ball security','keeps possession','keeps the ball','retains possession','possession retention','retains the ball'):
            with self.subTest(term=term): self.assertEqual(mapping('DM with high '+term),{P:('highest',20),**{m:('lowest',20) for m in LOSS}})
        for term in ('ball losses','turnovers'):
            self.assertEqual(mapping('DM with low '+term),{m:('lowest',20) for m in LOSS})
        self.assertEqual(mapping('DM who rarely loses the ball'),{m:('lowest',20) for m in LOSS})
        self.assertEqual(mapping('DM with low number of dispossessions'),{'dispossessed_p90':('lowest',20)})
    def test_conflict_explicit_numeric_has_priority(self):
        for q in ('DM with high dispossessions and high ball retention','DM with high ball retention and high dispossessions'):
            p=parse(q); self.assertEqual(mapping(q)['dispossessed_p90'],('highest',20)); self.assertTrue(any('Conflicting directions' in w for w in p['warnings']))
    def test_no_silent_defensive_proxy_from_position(self):
        self.assertEqual(mapping('midfielder who sits in front of the defence with accurate passing'),{P:('highest',20)})
        self.assertEqual(mapping('DM who can defend and passes accurately'),{'tackles_won_p90':('highest',20),'interceptions_p90':('highest',20),'ball_recoveries_p90':('highest',20),P:('highest',20)})
    def test_negation_and_ambiguity(self):
        p=parse('DM without high long ball and passing accuracy');self.assertFalse(p['features']);self.assertTrue(any('Negated shared' in w for w in p['warnings']))
        self.assertIsNone(parse('not a winger with dribbling rate')['role'])
        self.assertEqual(parse('not a winger but a striker with goals')['role'],'Striker')
        p=parse('DM with high progressive pass accuracy');self.assertFalse(p['features']);self.assertTrue(any('no exact registered' in w for w in p['warnings']))
    def test_suffix_modifiers(self):
        self.assertEqual(mapping('DM with pass accuracy high and dispossessions low'),{P:('highest',20),'dispossessed_p90':('lowest',20)})
    def test_full_plan_engine_handoff(self):
        p=parse('DM in Serie A 2025/26 under 25 with high long ball and passing accuracy and high ball retention, 1500 minutes')
        search=Mock(return_value=([],{}));run_plan(p,None,None,METRICS,search=search,criterion=lambda *x:x,preference=lambda *x:x)
        kw=search.call_args.kwargs
        self.assertEqual((kw['role'],kw['season'],kw['leagues'],kw['max_age'],kw['min_minutes']),('Defensive midfielder','2526',['ita'],24,1500))
        self.assertEqual(set(kw['criteria']),{(L,'highest',20),(P,'highest',20),('dispossessed_p90','lowest',20),('miscontrols_p90','lowest',20)})
        self.assertEqual(set(kw['preferences']),{(m,d,1) for m,d,_ in kw['criteria']})
    def test_offline_and_no_unsupported_substitution(self):
        with patch('socket.socket',side_effect=AssertionError('network attempted')),patch('urllib.request.urlopen',side_effect=AssertionError('network attempted')):
            p=parse('DM with high ball retention and pressing speed and transfer value')
            self.assertEqual({f['metric'] for f in p['features']},{P,*LOSS});self.assertTrue(any('pressing' in w for w in p['warnings']));self.assertTrue(any('transfer value' in w for w in p['warnings']))
    def test_followup_edited_thresholds(self):
        p=parse('DM with high ball retention');p['features'][1]['required_percent']=0
        p=parse('include long ball accuracy',previous=p)
        self.assertEqual(p['features'][1]['required_percent'],0);self.assertEqual(p['features'][1]['direction'],'lowest')
    def test_ui_new_metric_defaults(self):
        from pathlib import Path
        s=(Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_assistant_ui.py').read_text()
        self.assertIn("old['direction'] if m==old['metric']",s);self.assertIn("'lowest' if m in DEFAULT_LOW",s)
