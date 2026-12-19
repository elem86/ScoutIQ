"""Everyday football attributes, mixed full sentences, and scope boundaries."""
import unittest
from unittest.mock import Mock
from test_scoutiq_recruitment_full_vocabulary import parse, METRICS
from src.scoutiq_recruitment_assistant import run_plan, GROUPS
from src.scoutiq_recruitment_concepts import attribute_concepts, UNMEASURED_QUALIFIED_CONCEPTS

DEF={'tackles_won_p90':'highest','interceptions_p90':'highest','ball_recoveries_p90':'highest'}
P='pass_accuracy_pct_benchmark'; L='long_ball_accuracy_pct_benchmark'
RET={P:'highest','miscontrols_p90':'lowest','dispossessed_p90':'lowest'}

def directions(plan):
    return {f['metric']:f['direction'] for f in plan['features']}

class AttributeConceptTests(unittest.TestCase):
    def test_exact_user_query(self):
        q="I'm looking for a midfielder that plays in front of the defence, with high defensive skills and good long ball and passing accuracy"
        p=parse(q)
        self.assertEqual(p['role'],'Defensive midfielder')
        self.assertEqual(directions(p),{**DEF,L:'highest',P:'highest'})
        self.assertTrue(all(f['required_percent']==20 for f in p['features']))
        self.assertFalse(any('Not fully interpreted' in w or 'spelling correction' in w for w in p['warnings']),p['warnings'])
        self.assertTrue(any('statistical proxies' in w for w in p['warnings']))
    def test_everyday_defensive_variants(self):
        for term in ('defensive skill','defensive skills','defensive skillset','defensive skill set','defending ability','defence qualities','defense capabilities','defensive prowess','defensive competence','defensive proficiency','defensive aptitude','defensive effectiveness','defensive actions','defensively sound','strong defensively','breaks up attacks'):
            with self.subTest(term=term):
                p=parse('DM with '+term)
                self.assertEqual(directions(p),DEF)
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']))
    def test_defence_and_retention_are_distinct(self):
        p=parse('DM with high defensive skills and high ball retention')
        self.assertEqual(directions(p),{**DEF,**RET})
        self.assertEqual(len(p['features']),6)
        self.assertEqual(directions(parse('DM with low ball losses')),{'miscontrols_p90':'lowest','dispossessed_p90':'lowest'})
    def test_general_attributes_across_families(self):
        cases={
            'winger with high dribbling ability and goal contribution':{'dribbles_completed_p90':'highest','dribble_success_pct_benchmark':'highest','goal_assists_p90':'highest'},
            'striker with excellent finishing skills':{'non_penalty_goals_p90':'highest','npg_minus_npxg_p90':'highest','shot_on_target_pct_benchmark':'highest'},
            'attacking midfielder with high creativity and passing ability':{'key_passes_p90':'highest','xa_p90':'highest','big_chances_created_p90':'highest',P:'highest','progressive_passes_p90':'highest'},
            'centre-back with aerial skills and tackling qualities':{'aerials_won_p90':'highest','aerial_success_pct_benchmark':'highest','tackles_won_p90':'highest','tackle_success_pct_benchmark':'highest'},
            'full-back with good crossing ability and high discipline':{'crosses_completed_p90':'highest','cross_accuracy_pct_benchmark':'highest','fouls_committed_p90':'lowest','yellow_cards_p90':'lowest','red_cards_p90':'lowest'},
            'CM with good first touch and long passing skills':{'miscontrols_p90':'lowest','dispossessed_p90':'lowest','long_balls_completed_p90':'highest',L:'highest'},
            'winger with attacking skills':{'goal_assists_p90':'highest','npxg_p90':'highest','key_passes_p90':'highest'},
        }
        for q,expected in cases.items():
            with self.subTest(q=q):
                p=parse(q); self.assertEqual(directions(p),expected)
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']),p['warnings'])
    def test_adjectives_qualify_concept_not_raw_statistic(self):
        for adj in ('low','poor','weak','limited'):
            self.assertEqual(directions(parse('DM with '+adj+' defensive skills')),{m:'lowest' for m in DEF})
        self.assertEqual(directions(parse('DM with high dispossessions')),{'dispossessed_p90':'highest'})
        self.assertEqual(directions(parse('DM with high ball retention skills')),RET)
    def test_unsupported_qualified_attributes_not_substituted(self):
        for term in UNMEASURED_QUALIFIED_CONCEPTS:
            with self.subTest(term=term):
                p=parse('DM with '+term)
                self.assertFalse(p['features'])
                self.assertTrue(any('no exact registered' in w for w in p['warnings']),p['warnings'])
    def test_generic_and_negated_skills(self):
        for term in ('good skills','without defensive skills','no defensive ability','not high defensive skills'):
            p=parse('DM with '+term); self.assertFalse(p['features']); self.assertTrue(any('Not fully interpreted' in w or 'Negated phrase' in w for w in p['warnings']))
    def test_contractions_not_positions(self):
        for start in ("I'm looking for",'I’m looking for',"We’re looking for","I'd like"):
            p=parse(start+' a DM with defensive skills'); self.assertEqual(p['role'],'Defensive midfielder'); self.assertEqual(directions(p),DEF)
            self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']),p['warnings'])
    def test_followup_does_not_reset_thresholds(self):
        p=parse('DM in Serie A 2025/26 under 24 with top 10% pass accuracy')
        f=parse('also high defensive skills',previous=p)
        self.assertEqual(directions(f),{P:'highest',**DEF});self.assertEqual(f['features'][0]['required_percent'],10)
        for k in ('role','season','leagues','max_age','min_minutes','top_k'): self.assertEqual(p[k],f[k])
    def test_no_registry_drift(self):
        for phrase,metrics in attribute_concepts().items():
            self.assertTrue(set(metrics)<=set(METRICS),phrase)
            self.assertIn(phrase,GROUPS)
    def test_search_handoff(self):
        p=parse("I'm looking for a midfielder that plays in front of the defence, with high defensive skills and good long ball and passing accuracy, 2025/26")
        search=Mock(return_value=([],{})); run_plan(p,None,None,METRICS,search=search,criterion=lambda *x:x,preference=lambda *x:x)
        self.assertEqual(set(search.call_args.kwargs['criteria']),{(m,'highest',20) for m in (*DEF,L,P)})
    def test_glossary_includes_attribute_proxies(self):
        from pathlib import Path
        ui=(Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_assistant_ui.py').read_text()
        self.assertIn('for phrase, ids in GROUPS.items()',ui)
        self.assertIn('Suggested statistics:',ui)

if __name__=='__main__': unittest.main()
