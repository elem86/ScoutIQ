import unittest
from unittest.mock import patch
from test_scoutiq_recruitment_full_vocabulary import parse, ids

class ContextTests(unittest.TestCase):
    def test_exact_user_request(self):
        p=parse('Midfielder who sits deep and have accurate long balls.')
        self.assertEqual(p['role'],'Defensive midfielder')
        self.assertEqual(p['features'],[dict(metric='long_ball_accuracy_pct_benchmark',direction='highest',weight=1,required_percent=20)])
        self.assertTrue(any('Contextual role suggestion' in w and 'not directly measured' in w for w in p['warnings']))
        self.assertFalse(any('Not fully interpreted' in w or 'spelling correction' in w for w in p['warnings']))
    def test_defensive_midfield_descriptions(self):
        for phrase in ('midfielder who usually sits very deep','midfielder who likes to sit deeper','midfielder operating deep','midfielder who plays just in front of the defence','midfielder who screens the back four','midfielder who shields the center backs','midfielder who plays in a deep position','midfielder who drops between the centre-backs','deep sitting midfielder','deep lying midfielder','midfielder who anchors the midfield','midfielder who plays at the base of midfield'):
            with self.subTest(phrase=phrase):
                p=parse(phrase+' with accurate long balls')
                self.assertEqual(p['role'],'Defensive midfielder'); self.assertEqual(ids(p),['long_ball_accuracy_pct_benchmark'])
                self.assertFalse(any('Not fully interpreted' in w or 'spelling correction' in w for w in p['warnings']),p['warnings'])
    def test_central_and_advanced_role_descriptions(self):
        for phrase,role in [('midfielder who gets up and down the pitch','Central midfielder'),('midfielder who links defence and attack','Central midfielder'),('two-way midfielder','Central midfielder'),('midfielder who plays between the lines','Attacking midfielder'),('midfielder who operates behind the striker','Attacking midfielder'),('midfielder who plays just behind the front two','Attacking midfielder'),('midfielder who plays in the number 10 role','Attacking midfielder')]:
            with self.subTest(phrase=phrase):
                p=parse(phrase+' with goal contribution'); self.assertEqual(p['role'],role); self.assertEqual(ids(p),['goal_assists_p90'])
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']),p['warnings'])
    def test_other_role_context(self):
        for phrase,role in [('defender who plays in the middle of the back line','Centre-back'),('wide player who plays as part of a back four','Full-back'),('wide player who operates in a back five','Wide defensive role'),('forward who leads the line','Striker'),('attacker who plays through the middle','Striker'),('forward who stays out wide','Winger'),('attacker who plays on the left wing','Winger')]:
            with self.subTest(phrase=phrase):
                p=parse(phrase+' with pass accuracy'); self.assertEqual(p['role'],role); self.assertEqual(ids(p),['pass_accuracy_pct_benchmark'])
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']),p['warnings'])
    def test_accuracy_grammar(self):
        for phrase in ('accurate long ball','accurate long balls','accurate long passes','precise long range passes','long balls are accurate','plays long balls accurately','hits long passes precisely','long balls are consistently accurate','consistently accurate long balls'):
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('midfielder who sits deep and has '+phrase)),['long_ball_accuracy_pct_benchmark'])
    def test_accuracy_other_families(self):
        for phrase,expected in [('accurate passes','pass_accuracy_pct_benchmark'),('crosses are accurate','cross_accuracy_pct_benchmark'),('plays through balls accurately','through_ball_accuracy_pct_benchmark'),('precise shots','shot_on_target_pct_benchmark')]:
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('winger with '+phrase)),[expected])
    def test_volume_kept_separate(self):
        self.assertEqual(ids(parse('midfielder who sits deep and completes many long balls')),['long_balls_completed_p90'])
        self.assertEqual(ids(parse('midfielder who sits deep and long balls per 90')),['long_balls_completed_p90'])
    def test_explicit_role_wins(self):
        p=parse('central midfielder who sits deep and has accurate long balls'); self.assertEqual(p['role'],'Central midfielder'); self.assertTrue(any('explicit recorded role is retained' in w for w in p['warnings']))
        self.assertEqual(parse('striker who sits deep and has accurate long balls')['role'],'Striker')
    def test_ambiguous_or_negated(self):
        for q in ('midfielder with accurate long balls','player who sits deep with accurate long balls','midfielder who does not sit deep and has accurate long balls','midfielder who never sits deep and has accurate long balls','midfielder who sits deep or midfielder who plays behind the striker','midfielder who sits deep or plays behind the striker','winger or midfielder who sits deep'):
            with self.subTest(q=q): self.assertIsNone(parse(q)['role'])
    def test_no_unrequested_hard_filters(self):
        p=parse('midfielder who screens the back four'); self.assertEqual(p['role'],'Defensive midfielder'); self.assertEqual(ids(p),[])
    def test_unknown_attributes_remain_visible(self):
        p=parse('midfielder who sits deep and has exceptional spatial awareness and accurate long balls'); self.assertEqual(p['role'],'Defensive midfielder'); self.assertTrue(any('spatial awareness' in w for w in p['warnings']))
    def test_followup_and_thresholds(self):
        p=parse('midfielder who sits deep and top 10% long ball accuracy'); self.assertEqual(p['features'][0]['required_percent'],10)
        f=parse('include key passes',previous=p); self.assertEqual(f['role'],'Defensive midfielder'); self.assertEqual([x['required_percent'] for x in f['features']],[10,20])
    def test_no_network(self):
        with patch('socket.socket',side_effect=AssertionError('network attempted')),patch('urllib.request.urlopen',side_effect=AssertionError('network attempted')):
            self.assertEqual(parse('midfielder who sits deep with accurate long balls')['role'],'Defensive midfielder')
