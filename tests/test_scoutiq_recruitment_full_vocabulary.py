"""Whole-registry vocabulary audit and realistic independent search cases."""
import unittest
from unittest.mock import patch
from src.scoutiq_recruitment_assistant import ROLES, offline_plan, _all_hits, normalize, _language_vocabulary
from src.scoutiq_recruitment_vocabulary import METRIC_TERMS, REGISTRY_ALIASES

# Independent snapshot of the existing registry, with one natural-language
# request per metric. The local full-repository test also checks the real keys.
CANONICAL = {
 'goals_p90':'goals per 90', 'non_penalty_goals_p90':'non-penalty goals',
 'xg_p90':'expected goals per 90', 'npxg_p90':'xG excluding penalties',
 'shots_p90':'shot attempts', 'shots_on_target_p90':'shots on target per 90',
 'shots_inside_box_p90':'shots from inside the box', 'big_chances_p90':'big scoring chances',
 'big_chances_missed_p90':'big chances missed', 'assists_p90':'assist output', 'xa_p90':'expected assist rate',
 'key_passes_p90':'chances created', 'big_chances_created_p90':'creates clear-cut chances',
 'passes_into_box_p90':'passes into the penalty area', 'crosses_completed_p90':'completed crosses',
 'through_balls_completed_p90':'successful through passes', 'touches_p90':'touches of the ball',
 'passes_p90':'pass attempts', 'passes_completed_p90':'successful passes per 90',
 'progressive_passes_p90':'progressive pass rate', 'passes_final_third_p90':'passes into the final third',
 'long_balls_completed_p90':'completed long passes', 'dribbles_p90':'dribbles attempted',
 'dribbles_completed_p90':'successful take-ons', 'fouls_won_p90':'draws fouls',
 'dispossessed_p90':'dispossession rate', 'miscontrols_p90':'heavy touches',
 'tackles_p90':'tackles per 90', 'tackles_won_p90':'successful tackles per 90',
 'interceptions_p90':'interception', 'clearances_p90':'clearance rate', 'shot_blocks_p90':'blocks shots',
 'pass_blocks_p90':'blocks passes', 'ball_recoveries_p90':'wins possession back',
 'aerials_p90':'aerial duels contested', 'aerials_won_p90':'headers won per 90',
 'dribbled_past_p90':'beaten by dribbles', 'fouls_committed_p90':'fouls conceded',
 'yellow_cards_p90':'yellow cards', 'red_cards_p90':'red cards',
 'errors_leading_to_shot_p90':'mistakes leading to shots', 'errors_leading_to_goal_p90':'mistakes that cost goals',
 'saves_p90':'saves per 90', 'claims_p90':'claims crosses', 'claims_failed_p90':'failed claims',
 'punches_p90':'punches crosses', 'keeper_sweeper_p90':'sweeper actions', 'smothers_p90':'smothers the ball',
 'keeper_pickups_p90':'goalkeeper pickups', 'goal_kicks_p90':'goal kicks', 'keeper_throws_p90':'keeper throws',
 'pass_accuracy_pct_benchmark':'passing completion percentage', 'cross_accuracy_pct_benchmark':'crossing accuracy',
 'long_ball_accuracy_pct_benchmark':'long pass accuracy', 'through_ball_accuracy_pct_benchmark':'through pass completion rate',
 'dribble_success_pct_benchmark':'dribbling rate', 'tackle_success_pct_benchmark':'tackles won percentage',
 'aerial_success_pct_benchmark':'headers won rate', 'shot_on_target_pct_benchmark':'shot accuracy',
 'npg_minus_npxg_p90':'finishing above expected', 'assists_minus_xa_p90':'assists above expected',
 'goal_assists_p90':'goal contribution', 'goals':'total goals', 'assists':'total assists',
 'xg':'total expected goals', 'xa':'total expected assists', 'goal_assists':'total goal involvement',
}
METRICS={m:m for m in CANONICAL}
SEASONS=['2526','2425']; LEAGUES={'ita':'Serie A','eng':'Premier League','ger':'Bundesliga'}
GK={'saves_p90','claims_p90','claims_failed_p90','punches_p90','keeper_sweeper_p90','smothers_p90','keeper_pickups_p90','goal_kicks_p90','keeper_throws_p90'}

def parse(q,previous=None,metrics=METRICS):
    return offline_plan(q,ROLES,SEASONS,LEAGUES,metrics,previous=previous)

def ids(p): return [x['metric'] for x in p['features']]

class FullVocabularyTests(unittest.TestCase):
    def test_registry_coverage(self):
        self.assertEqual(len(CANONICAL),67)
        self.assertEqual(set(METRIC_TERMS),set(CANONICAL))
        self.assertTrue(all(set(ms)<=set(CANONICAL) for _,ms in REGISTRY_ALIASES))
        try:
            from src.scoutiq_criteria_search import METRICS as actual
        except ImportError:
            return  # Snapshot is still checked; actual registry checked in installed repo.
        self.assertEqual(set(actual),set(CANONICAL))
    def test_all_registered_statistics(self):
        for metric,phrase in CANONICAL.items():
            with self.subTest(metric=metric,phrase=phrase):
                p=parse('Looking for a '+('goalkeeper' if metric in GK else 'winger')+' with '+phrase)
                self.assertEqual(ids(p),[metric]); self.assertEqual(p['features'][0]['required_percent'],20)
    def test_every_curated_surface_form(self):
        for metric,terms in METRIC_TERMS.items():
            for phrase in terms:
                with self.subTest(metric=metric,phrase=phrase):
                    p=parse('Looking for a '+('goalkeeper' if metric in GK else 'winger')+' with '+phrase)
                    self.assertEqual(ids(p),[metric])
    def test_generated_registry_phrase_index(self):
        _,vocabulary,_,_=_language_vocabulary(tuple(METRICS.items()))
        for phrase,group in REGISTRY_ALIASES:
            with self.subTest(phrase=phrase,group=group):
                q=normalize(phrase)
                self.assertEqual([(a,b,g) for a,b,_,g in _all_hits(q,vocabulary)],[(0,len(q),group)])
    def test_exact_user_sentence(self):
        p=parse('I need a winger with high goal contribution and dribbling rate.')
        self.assertEqual(p['role'],'Winger')
        self.assertEqual([(f['metric'],f['direction'],f['weight'],f['required_percent']) for f in p['features']], [('goal_assists_p90','highest',1,20),('dribble_success_pct_benchmark','highest',1,20)])
        self.assertFalse(any('Not fully interpreted' in w or 'spelling correction' in w for w in p['warnings']))
        self.assertTrue(any('success percentage' in w for w in p['warnings']))
    def test_goal_contribution_compositions(self):
        for phrase in ('G+A','g + a','G/A','G & A','goal contribution','goal contributions','goal involvement','direct goal involvements','goals and assists combined','assists plus goals','goal + assists','goal/assists','goals & assists per90','goal contribution rate','g+a output','scoring and assisting'):
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('winger with high '+phrase)),['goal_assists_p90'])
    def test_total_vs_rate(self):
        for phrase in ('total G+A','season goal contributions','goal contribution per season','goals plus assists in total','combined total goals and assists'):
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('winger with high '+phrase)),['goal_assists'])
        self.assertEqual(ids(parse('winger with high goals and low assists')),['goals_p90','assists_p90'])
        self.assertEqual(ids(parse('winger with high goal contribution and total goals')),['goal_assists_p90','goals'])
    def test_rate_vs_volume(self):
        for q,expected in [('dribbling rate','dribble_success_pct_benchmark'),('dribbling rate per 90','dribbles_p90'),('dribbles per 90','dribbles_p90'),('successful dribbles per 90','dribbles_completed_p90'),('dribble win rate','dribble_success_pct_benchmark'),('passing rate','pass_accuracy_pct_benchmark'),('passing rate per 90','passes_p90'),('tackling rate per 90','tackles_p90'),('tackle win rate','tackle_success_pct_benchmark')]:
            with self.subTest(q=q): self.assertEqual(ids(parse('winger with '+q)),[expected])
    def test_spoken_success_composition(self):
        for q,expected in [('wins the majority of his aerial duels','aerial_success_pct_benchmark'),('completes a high percentage of her dribbles','dribble_success_pct_benchmark'),('completes a high proportion of their passes','pass_accuracy_pct_benchmark'),('completes most of his long passes','long_ball_accuracy_pct_benchmark'),('completes a high percentage of crosses','cross_accuracy_pct_benchmark'),('wins most of his tackles','tackle_success_pct_benchmark')]:
            with self.subTest(q=q): self.assertEqual(ids(parse('winger who '+q)),[expected])
    def test_realistic_sentences(self):
        cases=[
            ('I need a winger under 23 in Serie A 2025/26 with good goal involvement, accurate crosses and at least 1200 minutes.','Winger',['goal_assists_p90','cross_accuracy_pct_benchmark']),
            ('Looking for a central defender who wins most of his headers and cuts out passes.','Centre-back',['aerial_success_pct_benchmark','interceptions_p90']),
            ('A central midfielder who advances the ball by passing and regains possession.','Central midfielder',['progressive_passes_p90','ball_recoveries_p90']),
            ('Find a striker with xG excluding penalties, few missed big chances and a high scoring rate.','Striker',['npxg_p90','big_chances_missed_p90','goals_p90']),
            ('I need a full-back who completes a high percentage of crosses and wins the majority of his tackles.','Full-back',['cross_accuracy_pct_benchmark','tackle_success_pct_benchmark']),
            ('Goalkeeper with accurate long passes, few failed claims and sweeping actions.','Goalkeeper',['long_ball_accuracy_pct_benchmark','claims_failed_p90','keeper_sweeper_p90']),
            ('A holding midfielder with high ball regains, low dispossession rate and progressive passing.','Defensive midfielder',['ball_recoveries_p90','dispossessed_p90','progressive_passes_p90']),
            ('Attacking midfielder with high expected assists and creates big chances.','Attacking midfielder',['xa_p90','big_chances_created_p90']),
            ('Wing-back with successful crosses and successful take-ons.','Wide defensive role',['crosses_completed_p90','dribbles_completed_p90']),
        ]
        for q,role,expected in cases:
            with self.subTest(q=q):
                p=parse(q); self.assertEqual(p['role'],role); self.assertEqual(ids(p),expected)
                self.assertFalse(any('Not fully interpreted' in w or 'spelling correction' in w for w in p['warnings']),p['warnings'])
    def test_no_silent_substitution(self):
        for phrase in ('expected goal contribution','xG + xA','goal contribution percentage','goal conversion rate','xG per shot','goals per game','goal contribution share','open play goals','save percentage','ground duel win rate','progressive pass completion rate','crossing rate per 90','goals or assists'):
            with self.subTest(phrase=phrase):
                p=parse('winger with '+phrase)
                if phrase=='goals or assists':
                    self.assertEqual(ids(p),['goals_p90','assists_p90']); self.assertTrue(any('Alternative/conditional' in w for w in p['warnings']))
                else:
                    self.assertEqual(ids(p),[]); self.assertTrue(any('no exact registered statistic' in w for w in p['warnings']))
    def test_unsupported_alongside_recognized(self):
        p=parse('winger with goal contribution, acceleration and xG per shot')
        self.assertEqual(ids(p),['goal_assists_p90'])
        self.assertTrue(any('acceleration' in w for w in p['warnings'])); self.assertTrue(any('xg per shot' in w for w in p['warnings']))
    def test_registered_but_unavailable(self):
        p=parse('winger with goal contribution and dribbling rate',metrics={'goals_p90':'Goals / 90','dribbles_p90':'Dribbles / 90'})
        self.assertEqual(ids(p),[]); self.assertTrue(any('not in this catalogue' in w for w in p['warnings']))
    def test_explicit_thresholds_and_followups(self):
        p=parse('winger with top 10% goal contribution and top 30% dribbling rate')
        self.assertEqual([f['required_percent'] for f in p['features']],[10,30]); q=parse('remove dribbling rate',previous=p)
        self.assertEqual(ids(q),['goal_assists_p90']); self.assertEqual(q['features'][0]['required_percent'],10)
        q=parse('include successful dribbles per 90',previous=q)
        self.assertEqual(ids(q),['goal_assists_p90','dribbles_completed_p90']); self.assertEqual([f['required_percent'] for f in q['features']],[10,20])
    def test_typos_and_common_words(self):
        self.assertEqual(ids(parse('Looking for a winger with goal contribution')),['goal_assists_p90'])
        self.assertEqual(parse('Looking for a striekr with goal contribution')['role'],'Striker')
    def test_normalized_boundary(self):
        vocab=[('goal contribution',('a',)),('contribution',('b',)),('goal',('c',))]
        self.assertEqual([h[3] for h in _all_hits(normalize('goal contribution, goal'),vocab)],[('a',),('c',)])
        self.assertEqual(_all_hits(normalize('goalkeeper'),vocab),[])
    def test_no_network(self):
        with patch('socket.socket',side_effect=AssertionError('network attempted')),patch('urllib.request.urlopen',side_effect=AssertionError('network attempted')):
            self.assertEqual(ids(parse('winger with goal contribution and dribbling rate')),['goal_assists_p90','dribble_success_pct_benchmark'])
