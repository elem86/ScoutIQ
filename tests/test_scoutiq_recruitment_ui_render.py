"""Exercise the real page/editor path with a Streamlit widget test double.
No actual Streamlit, catalogue or database required for these regressions.
"""
import importlib.util
from contextlib import nullcontext
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
import pandas as pd
from test_scoutiq_recruitment_full_vocabulary import METRICS, parse

DEF={'tackles_won_p90','interceptions_p90','ball_recoveries_p90'}
PASS={'pass_accuracy_pct_benchmark','progressive_passes_p90'}
QUERY='Central defender with good defense and ball playing skills.'

class Widgets(types.ModuleType):
    def __init__(self,query=QUERY,season=None,term='',manual=False):
        super().__init__('streamlit'); self.session_state={}; self.query=query; self.season=season; self.term=term; self.manual=manual; self.labels={}; self.errors=[]; self.warnings=[]
    def columns(self,n): return [self]*(n if isinstance(n,int) else len(n))
    def expander(self,*a,**kw): return nullcontext()
    def text_input(self,*a,**kw): return self.term
    def text_area(self,*a,**kw): return self.query
    def checkbox(self,*a,**kw): return kw.get('value',False)
    def button(self,label,**kw): return label==('Start with manual settings' if self.manual else 'Interpret recruitment request')
    def selectbox(self,label,options,index=0,format_func=str,**kw):
        self.labels[label]=[format_func(v) for v in options]
        return self.season if label=='Season' and self.season else options[index]
    def multiselect(self,label,options,default=(),format_func=str,**kw):
        self.labels[label]=[format_func(v) for v in options]; return list(default)
    def number_input(self,*a,**kw): return kw['value']
    def error(self,msg): self.errors.append(msg)
    def warning(self,msg): self.warnings.append(msg)
    def __getattr__(self,name):
        if name in {'title','caption','dataframe','write','info','subheader'}: return lambda *a,**kw: None
        raise AttributeError(name)

def module(name,**attrs):
    m=types.ModuleType(name); m.__dict__.update(attrs);return m

def render(query=QUERY,season=None,term='',manual=False):
    st=Widgets(query,season,term,manual)
    mock_modules={
        'streamlit':st,
        'src.scoutiq_criteria_search':module('src.scoutiq_criteria_search',METRICS=METRICS,available_metrics=lambda *a:list(METRICS)),
        'src.scoutiq_criteria_ui':module('src.scoutiq_criteria_ui',metric_name=lambda m:METRICS[m]),
        'src.scoutiq_nine_role_similarity':module('src.scoutiq_nine_role_similarity',ROLE='position_group_observed'),
        'src.scoutiq_nine_role_app_support':module('src.scoutiq_nine_role_app_support',profile_key=lambda r:(),profile_label=str,league_label=str,season_label=lambda y:f'{y}/{str(y+1)[-2:]}',age_label=str,sample_label=str),
        'src.scoutiq_shadow_quick_add_ui':module('src.scoutiq_shadow_quick_add_ui',batch_add_button=lambda *a:None),
    }
    spec=importlib.util.spec_from_file_location('_recruitment_ui_test_target',Path(__file__).resolve().parents[1]/'src/scoutiq_recruitment_assistant_ui.py')
    ui=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,mock_modules):
        spec.loader.exec_module(ui)
        profiles=pd.DataFrame({'position_group_observed':['Centre-back','Centre-back'],'season':['2526','2425'],'season_start':[2025,2024],'comp':['ita','ita']})
        ui.assistant_page(profiles,object(),lambda *a:None,lambda *a:None)
    return st

class PageRegressionTests(unittest.TestCase):
    def test_glossary_does_not_overwrite_season_labels(self):
        for term in ('','defense','ball playing','unmatched query'):
            with self.subTest(term=term):
                st=render(term=term)
                self.assertEqual(st.labels['Season'],['Choose season…','2025/26','2024/25'])
                self.assertEqual(st.errors,[])
                self.assertEqual(len(st.session_state['nlrecruit_draft']['features']),5)
    def test_editor_selected_season_and_plan(self):
        for query in (QUERY,QUERY+' 2024/25'):
            st=render(query,season='2425')
            self.assertEqual(st.errors,[])
            p=st.session_state['nlrecruit_edited']; self.assertEqual(p['season'],'2425')
            self.assertEqual({f['metric'] for f in p['features']},DEF|PASS)
            self.assertTrue(all(f['direction']=='highest' and f['required_percent']==20 for f in p['features']))
    def test_manual_setup_also_renders(self):
        st=render(manual=True);self.assertEqual(st.errors,[]);self.assertIn('2025/26',st.labels['Season'])
    def test_defense_and_ball_playing_variants(self):
        for q in (QUERY,'Central defender with good defence and ball-playing skills','CB with strong defending and ball playing ability','CB with good in defence and ball playing qualities'):
            with self.subTest(q=q):
                p=parse(q);self.assertEqual(p['role'],'Centre-back'); self.assertEqual({f['metric'] for f in p['features']},DEF|PASS)
                self.assertFalse(any('Not fully interpreted' in w for w in p['warnings']),p['warnings'])
    def test_role_reference_is_not_defending_requirement(self):
        p=parse('midfielder who sits in front of the defence with accurate passing')
        self.assertEqual({f['metric'] for f in p['features']},{'pass_accuracy_pct_benchmark'})
        p=parse('CB with defensive awareness and good ball playing skills')
        self.assertEqual({f['metric'] for f in p['features']},PASS)
        self.assertTrue(any('no exact registered' in w for w in p['warnings']))

if __name__=='__main__':unittest.main()
