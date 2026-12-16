"""Natural scouting phrasing: literal user report, grammar and safe defaults."""
import unittest
from test_scoutiq_recruitment_full_vocabulary import parse
P='pass_accuracy_pct_benchmark'; A='aerial_success_pct_benchmark'
def metrics(plan):
    return {f['metric']:(f['direction'],f['required_percent']) for f in plan['features']}
class NaturalScoutingTests(unittest.TestCase):
    def test_exact_user_request(self):
        p=parse('Defender good with the feet who is also physical good with headers')
        self.assertEqual(p['role'],'Centre-back')
        self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20)})
        self.assertTrue(any('Assumed Centre-back' in w for w in p['warnings']))
        self.assertTrue(any('physical' in w and 'not directly measured' in w for w in p['warnings']))
        self.assertTrue(any('not a header-only statistic' in w for w in p['warnings']))
    def test_passing_and_heading_variants(self):
        for q in ('defender good with the feet and good with headers',
                  'Find me a defender who is comfortable with the ball at his feet and excellent at heading',
                  'I need a defender who is very good with their feet and strong with headers'):
            with self.subTest(q=q):
                p=parse(q);self.assertEqual(p['role'],'Centre-back');self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20)})
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
    def test_existing_aerial_bundle_preserved(self):
        p=parse('I need a defender who is very good with their feet and strong in aerial duels')
        self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20),'aerials_won_p90':('highest',20)})
    def test_explicit_positions_remain_authoritative(self):
        for q,r in [('full-back good with the feet and good with headers','Full-back'),('wing-back good with the feet','Wide defensive role'),('GK good with the feet','Goalkeeper'),('defender who plays in the middle of the back line and good with headers','Centre-back')]:
            with self.subTest(q=q):
                p=parse(q);self.assertEqual(p['role'],r);self.assertFalse(any('Assumed Centre-back' in w for w in p['warnings']))
    def test_no_guess_for_negation_or_ambiguous_roles(self):
        for q in ('not a defender with good feet','defender or winger with good feet','defender rather than full-back with good feet'):
            self.assertFalse(any('Assumed Centre-back' in w for w in parse(q)['warnings']))
        for q in ('CB without good with the feet','CB who is not good with the feet','CB who is never good with headers','CB with poor with headers'):
            self.assertFalse(metrics(parse(q)))
    def test_qualified_unmeasured_not_substituted(self):
        for q in ('CB who is good with the feet under pressure','CB good with both feet','CB with good with headers in tight spaces'):
            self.assertFalse(metrics(parse(q)))
    def test_existing_threshold_and_followup(self):
        p=parse('defender in Serie A 2025/26 under 24 with good with the feet and top 10% headers won rate')
        self.assertEqual(metrics(p),{P:('highest',20),A:('highest',10)})
        self.assertEqual((p['season'],p['leagues'],p['max_age']),('2526',['ita'],23))
        f=parse('also interceptions',previous=p);self.assertEqual(f['role'],'Centre-back');self.assertEqual(metrics(f)[A],('highest',10))
    def test_generic_defender_not_inferred_from_other_context(self):
        for q in ('midfielder with good with the feet','player who beats a defender','winger who beats a defender'):
            self.assertFalse(any('Assumed Centre-back' in w for w in parse(q)['warnings']))
if __name__=='__main__':unittest.main()
