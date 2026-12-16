"""Regression coverage for everyday football scouting language."""
import unittest
from test_scoutiq_recruitment_full_vocabulary import parse, METRICS
from src.scoutiq_recruitment_concepts import FOOTBALL_IDIOMS, FOOTBALL_IDIOM_PHRASES
P='pass_accuracy_pct_benchmark'; L='long_ball_accuracy_pct_benchmark'; SW='keeper_sweeper_p90'

def directions(plan):
    return {f['metric']:f['direction'] for f in plan['features']}

class FootballIdiomTests(unittest.TestCase):
    def test_exact_user_request(self):
        p=parse('I need sweeper keeper with good feet')
        self.assertEqual(p['role'],'Goalkeeper')
        self.assertEqual(directions(p),{SW:'highest',L:'highest',P:'highest'})
        self.assertTrue(all(f['required_percent']==20 for f in p['features']))
        self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
        self.assertTrue(any('good feet' in w and 'proxy' in w for w in p['warnings']))
    def test_keeper_variants(self):
        for term in ('good feet','great feet','excellent feet','good with his feet','good with her feet','good with their feet','comfortable with the ball at his feet','good with ball at feet','pass success','passing success'):
            with self.subTest(term=term):
                self.assertEqual(directions(parse('GK with '+term)),{P:'highest'})
        for term in ('sweeper goalkeeper','sweeper goalie'):
            p=parse('I need a '+term+' with good feet')
            self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(directions(p),{SW:'highest',L:'highest',P:'highest'})
        for term in ('ball playing goalkeeper','ball playing keeper'):
            p=parse('I need a '+term);self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(directions(p),{P:'highest'})
    def test_realistic_outfield_requests(self):
        cases=(
            ('CB who plays through the lines', 'Centre-back',{'progressive_passes_p90':'highest'}),
            ('fullback with good delivery from wide areas','Full-back',{'crosses_completed_p90':'highest','cross_accuracy_pct_benchmark':'highest'}),
            ('wingback who pings diagonals','Wide defensive role',{'long_balls_completed_p90':'highest'}),
            ('DM who mops up loose balls','Defensive midfielder',{'ball_recoveries_p90':'highest'}),
            ('CM who switches play accurately','Central midfielder',{L:'highest'}),
            ('AM who provides the final ball','Attacking midfielder',{'key_passes_p90':'highest','xa_p90':'highest','big_chances_created_p90':'highest'}),
            ('winger who beats a man one on one','Winger',{'dribbles_completed_p90':'highest','dribble_success_pct_benchmark':'highest'}),
            ('striker who holds the ball up and puts chances away','Striker',{P:'highest','miscontrols_p90':'lowest','dispossessed_p90':'lowest','non_penalty_goals_p90':'highest','npg_minus_npxg_p90':'highest','shot_on_target_pct_benchmark':'highest'}),
        )
        for q,role,expected in cases:
            with self.subTest(q=q):
                p=parse(q);self.assertEqual(p['role'],role);self.assertEqual(directions(p),expected)
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
    def test_negation(self):
        for q in ('GK without good feet','GK who is not good with his feet','GK who does not have good feet',"GK who doesn't have good feet",'GK who is never comfortable with his feet'):
            with self.subTest(q=q):
                p=parse(q);self.assertNotIn(P,directions(p));self.assertTrue(any('Negated phrase' in w for w in p['warnings']))
    def test_unmeasured_quality_not_substituted(self):
        for phrase in ('good feet under pressure','good feet in tight spaces','good with both feet','safe hands','wins second balls','runs in behind','good feet when pressed'):
            with self.subTest(phrase=phrase):
                p=parse('GK with '+phrase);self.assertFalse(p['features']);self.assertTrue(any('no exact registered statistic' in w for w in p['warnings']))
        p=parse('GK with good feet and high save percentage');self.assertEqual(directions(p),{P:'highest'});self.assertTrue(any('save percentage' in w for w in p['warnings']))
    def test_scope_and_followup(self):
        p=parse('GK in Serie A 2025/26 under 24 with good feet and top 10% long pass accuracy')
        self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(p['season'],'2526');self.assertEqual(p['leagues'],['ita']);self.assertEqual(p['max_age'],23)
        self.assertEqual({f['metric']:f['required_percent'] for f in p['features']},{P:20,L:10})
        follow=parse('also sweeper actions',previous=p)
        self.assertEqual(directions(follow),{P:'highest',L:'highest',SW:'highest'})
        self.assertEqual(follow['season'],p['season']);self.assertEqual(follow['max_age'],p['max_age'])
    def test_registry_and_missing_metric(self):
        self.assertEqual(len(FOOTBALL_IDIOM_PHRASES),sum(len(phrases) for _,phrases in FOOTBALL_IDIOMS))
        self.assertTrue(all(set(metrics)<=set(METRICS) for metrics,_ in FOOTBALL_IDIOMS))
        p=parse('GK with good feet',metrics={m:m for m in METRICS if m!=P})
        self.assertFalse(p['features']);self.assertTrue(any('not in this catalogue' in w for w in p['warnings']))
    def test_pass_accuracy_not_pass_volume(self):
        p=parse('GK with good feet and high successful passes per 90')
        self.assertEqual(directions(p),{P:'highest','passes_completed_p90':'highest'})
        p=parse('GK with good feet but low pass accuracy')
        self.assertEqual(directions(p),{P:'lowest'});self.assertTrue(any('Conflicting directions' in w for w in p['warnings']))

if __name__=='__main__':unittest.main()
