"""Regression checks for the profile-local Similar Players panel."""
import ast
from pathlib import Path

import unittest
from unittest.mock import MagicMock
import pandas as pd

from src.scoutiq_nine_role_navigation import apply_requested_navigation
from src.scoutiq_profile_recommendations import (
    FULL_REFERENCE, profile_search_filters, profile_recommendations, request_full_search,
)
from src.scoutiq_nine_role_app_support import profile_key
import test_scoutiq_nine_role_similarity as engine_tests


class ProfileRecommendationTests(unittest.TestCase):
    def setUp(self):
        self.engine = engine_tests.NineRoleEngineTests.small_engine()
        self.q = self.engine.reference('eng','2425',1,'Winger')

    def test_historical_reference_not_latest_season(self):
        cfg = profile_search_filters(self.q)
        self.assertEqual((cfg.season_min,cfg.season_max), (2024,2024))
        got = profile_recommendations(self.engine,self.q,ml_ready=True)
        self.assertEqual(got.recommendations.player_id.tolist(),[2])
        self.assertEqual(got.recommendations.season.tolist(),['2425'])
        self.assertTrue(got.recommendations.primary_position.eq('Winger').all())

    def test_preview_exact_backend_parity(self):
        got = profile_recommendations(self.engine,self.q,ml_ready=True,min_minutes=450,top_k=20)
        expected = self.engine.search(*profile_key(self.q),profile_search_filters(self.q,450,20))
        pd.testing.assert_frame_equal(got.recommendations,expected.recommendations)
        pd.testing.assert_frame_equal(got.explanations,expected.explanations)
        self.assertEqual(got.eligible_count,expected.eligible_count)
        self.assertNotIn(self.q.player_id,got.recommendations.player_id.tolist())

    def test_role_change_does_not_reuse_winger_results(self):
        cb = self.engine.reference('eng','2425',1,'Centre-back')
        got = profile_recommendations(self.engine,cb,ml_ready=True)
        self.assertTrue(got.recommendations.empty)
        self.assertEqual(got.eligible_count,0)

    def test_non_ml_reference_does_not_call_search(self):
        engine = MagicMock()
        self.assertIsNone(profile_recommendations(engine,self.q,ml_ready=False))
        engine.search.assert_not_called()

    def test_minute_filter_can_return_no_candidates(self):
        got = profile_recommendations(self.engine,self.q,ml_ready=True,min_minutes=1800)
        self.assertTrue(got.recommendations.empty)
        self.assertEqual(got.returned_count,0)

    def test_navigation_exact_reference_and_filters(self):
        state = {'nav':'Player profile','search_candidate':('eng','2526',4,'Winger'),'search_age_on':True,'search_leagues':['ita']}
        cfg = profile_search_filters(self.q,450,20)
        request_full_search(state,profile_key(self.q),cfg)
        self.assertEqual(state['nav'],'Player profile')
        self.assertEqual(state[FULL_REFERENCE],profile_key(self.q))
        self.assertEqual((state['search_start'],state['search_end'],state['search_minutes'],state['search_top']),(2024,2024,450,20))
        self.assertEqual(state['search_leagues'],[])
        self.assertFalse(state['search_age_on'])
        self.assertNotIn('search_candidate',state)
        apply_requested_navigation(state)
        self.assertEqual(state['nav'],'Similar players')
        with self.assertRaises(ValueError):
            request_full_search({},profile_key(self.q)[:3],cfg)

    def test_profile_panel_wired_before_technical_radar(self):
        text = (Path(__file__).resolve().parents[1]/'streamlit_app_v4.py').read_text(encoding='utf-8')
        nodes = {n.name:ast.get_source_segment(text,n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
        self.assertIn('similar_players_preview(engine, q, raw, ml_ready)',nodes['full_profile'])
        self.assertLess(nodes['full_profile'].index('similar_players_preview('),nodes['full_profile'].index('Advanced · Similarity-model feature radar'))
        self.assertIn('profile_recommendations(engine, q, ml_ready=ml_ready',nodes['similar_players_preview'])
        self.assertIn('on_click=request_full_search',nodes['similar_players_preview'])
        self.assertIn('on_click=request_comparison',nodes['similar_players_preview'])
        self.assertIn('save_profile_button(candidate',nodes['similar_players_preview'])
        self.assertIn('st.session_state.get(FULL_REFERENCE)',nodes['recruitment'])


if __name__ == '__main__': unittest.main()
