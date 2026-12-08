"""Real scout phrasing regression cases, offline only."""
import unittest
from src.scoutiq_recruitment_assistant import (
    ROLES, ALIASES, EXTRA, GROUPS, RATE_FAMILIES, RATE_ALIASES,
    SPOKEN_ALIASES, offline_plan, validate_plan,
)

METRICS={m:m for m in set(ALIASES)|set(EXTRA)|set(SPOKEN_ALIASES)|set(RATE_FAMILIES)|{m for group in GROUPS.values() for m in group}}
SEASONS=['2526','2425']; LEAGUES={'ita':'Serie A','eng':'Premier League'}
AERIAL='aerial_success_pct_benchmark'

def parse(q, previous=None, metrics=METRICS):
    return offline_plan(q,ROLES,SEASONS,LEAGUES,metrics,previous=previous)

def ids(p): return [f['metric'] for f in p['features']]

class LanguageVariationsTests(unittest.TestCase):
    def test_user_exact_request(self):
        p=parse('Looking for a central defender with good interception and headers won rate.')
        self.assertEqual(p['role'],'Centre-back')
        self.assertEqual(ids(p),['interceptions_p90',AERIAL])
        self.assertTrue(all(f['direction']=='highest' and f['required_percent']==20 and f['weight']==1 for f in p['features']))
        self.assertFalse(any('spelling correction' in w or 'Not fully interpreted' in w for w in p['warnings']))
        self.assertTrue(any('not a header-only statistic' in w for w in p['warnings']))
    def test_ratio_variants(self):
        for phrase in ('header win rate','headers won rate','headers won %','percentage of headers won','percentage of won headers','aerial duels won percentage','aerial challenge success ratio','win rate in aerial duels','wins most of his headers','wins a high percentage of his headers'):
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('centre-back with '+phrase)),[AERIAL])
    def test_header_volume(self):
        for phrase in ('headers won','headers won per 90','wins a lot of headers'):
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('centre-back with '+phrase)),['aerials_won_p90'])
    def test_other_ratio_families(self):
        for phrase,metric in [('tackles won rate','tackle_success_pct_benchmark'),('percentage of completed passes','pass_accuracy_pct_benchmark'),('successful dribbles percentage','dribble_success_pct_benchmark'),('crosses completed ratio','cross_accuracy_pct_benchmark'),('long passes completed percentage','long_ball_accuracy_pct_benchmark'),('through ball completion rate','through_ball_accuracy_pct_benchmark'),('shots on target percentage','shot_on_target_pct_benchmark')]:
            with self.subTest(phrase=phrase): self.assertEqual(ids(parse('central midfielder with '+phrase)),[metric])
    def test_specific_ratio_over_partial_volume(self):
        self.assertEqual(ids(parse('centre-back with aerial duels won and aerial duels won rate')),['aerials_won_p90',AERIAL])
    def test_single_metric_threshold(self):
        p=parse('centre-back top 20% headers won rate and bottom 10% errors leading to a goal')
        self.assertEqual([(f['metric'],f['direction'],f['required_percent']) for f in p['features']],[(AERIAL,'highest',20),('errors_leading_to_goal_p90','lowest',10)])
    def test_post_metric_threshold(self):
        p=parse('centre-back headers won rate in top 20%')
        self.assertEqual(p['features'][0]['required_percent'],20)
    def test_unknown_fragment_alongside_known(self):
        p=parse('central defender with good interceptions and exceptional spatial awareness')
        self.assertEqual(ids(p),['interceptions_p90'])
        self.assertTrue(p['warnings'][0].startswith('Not fully interpreted'))
        self.assertIn('spatial awareness',p['warnings'][0])
    def test_default_warning_no_false_unknown_for_sample(self):
        p=parse('Central midfielder under 23 in Serie A 2025/26 with excellent progressive passing and top 20% key passes, at least 1,500 minutes.')
        self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
    def test_specialized_unavailable_not_broader(self):
        for q in ('striker with header goals','striker with headers on target','goalkeeper with save rate','centre-back with interception percentage'):
            with self.subTest(q=q):
                p=parse(q); self.assertEqual(ids(p),[]); self.assertTrue(any('no exact registered statistic' in w for w in p['warnings']))
    def test_unavailable_ratio_does_not_fallback_to_volume(self):
        p=parse('centre-back with headers won rate',metrics={'aerials_won_p90':'Aerial duels won'})
        self.assertEqual(ids(p),[]); self.assertTrue(any('not in this catalogue' in w for w in p['warnings']))
    def test_negation(self):
        self.assertEqual(ids(parse('centre-back without headers won rate')),[])
    def test_follow_up_remove_rate_only(self):
        p=parse('centre-back with headers won and headers won rate')
        q=parse('remove headers won rate',previous=p); self.assertEqual(ids(q),['aerials_won_p90'])
    def test_follow_up_add_ratio_retains_scope(self):
        p=parse('centre-back in Serie A 2025/26 under 25 with interceptions and 1500 minutes')
        q=parse('include headers won rate',previous=p)
        self.assertEqual(ids(q),['interceptions_p90',AERIAL]); self.assertEqual((q['leagues'],q['season'],q['max_age'],q['min_minutes']),(['ita'],'2526',24,1500))
    def test_absolute_percentage_not_percentile(self):
        p=parse('centre-back with at least 70% headers won rate')
        self.assertEqual(p['features'][0]['required_percent'],20)
        self.assertTrue(any('Absolute statistical thresholds' in w for w in p['warnings']))
    def test_generated_aliases_unique(self):
        self.assertEqual(len(RATE_ALIASES),len(set(RATE_ALIASES)))
        self.assertTrue(all(m[0] in METRICS for _,m in RATE_ALIASES))

    def test_default_low_direction(self):
        p=parse('centre-back with few errors leading to a goal')
        self.assertEqual([(f['direction'],f['required_percent']) for f in p['features']],[('lowest',20)])
    def test_custom_threshold_not_overwritten(self):
        p=parse('centre-back with top 35% interceptions and top 10% headers won rate')
        self.assertEqual([f['required_percent'] for f in p['features']],[35,10])
    def test_followup_preserves_edited_zero(self):
        p=parse('centre-back with interceptions')
        p['features'][0]['required_percent']=0
        q=parse('include headers won rate',previous=p)
        self.assertEqual([f['required_percent'] for f in q['features']],[0,20])
    def test_clear_threshold_preserves_metric(self):
        p=parse('centre-back with headers won rate')
        q=parse('clear threshold for headers won rate',previous=p)
        self.assertEqual(ids(q),[AERIAL])
        self.assertEqual(q['features'][0]['required_percent'],0)
    def test_editor_default_uses_shared_constant(self):
        from pathlib import Path
        s=(Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_assistant_ui.py').read_text(encoding='utf-8')
        self.assertIn('weight=1,required_percent=DEFAULT_REQUIRED_PERCENT',s)
