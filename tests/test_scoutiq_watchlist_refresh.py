"""Offline UI regression: mutable counts never form part of selectbox labels."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

import pandas as pd


class RerunRequested(BaseException):
    """Model Streamlit's control-flow interruption after a successful write."""


class WatchlistRefreshTests(unittest.TestCase):
    def setUp(self):
        self.st = MagicMock()
        self.st.session_state = {'wl_selected': 1}
        # Import the real page code without requiring a Streamlit installation.
        source = Path(__file__).resolve().parents[1] / 'src' / 'scoutiq_watchlists_ui.py'
        spec = importlib.util.spec_from_file_location('_watchlist_ui_test', source)
        self.ui = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'streamlit': self.st}):
            spec.loader.exec_module(self.ui)
        self.rows = {1: [self.entry(11, 101)], 2: []}
        self.store = MagicMock()
        self.store.lists.side_effect = lambda: [
            {'id': i, 'name': name, 'entry_count': len(self.rows[i])}
            for i, name in [(1, 'Midfield'), (2, 'Other')]]
        self.store.entries.side_effect = lambda i: list(self.rows[i])
        self.ui.WatchlistStore = lambda: self.store
        # PDF widgets are separately tested; isolate count/navigation checks.
        self.ui.shortlist_report_panel = MagicMock()
        self.profiles = pd.DataFrame([
            {'comp': 'ita', 'season': '2526', 'season_start': 2025,
             'player_id': pid, 'position_group_observed': 'Central midfielder',
             'player': f'Player {pid}', 'profile_last_team': 'Club', 'minutes': 627}
            for pid in (101, 102)])
        self.picker = lambda *_: ('ita', '2526', 102, 'Central midfielder')
        self.st.form_submit_button.return_value = False
        self.st.checkbox.return_value = False
        self.st.rerun.side_effect = RerunRequested
        self.st.columns.return_value = (MagicMock(), MagicMock())
        self.st.selectbox.side_effect = self.selectbox
        self.st.button.return_value = False
        self.labels = []

    @staticmethod
    def entry(eid, pid):
        return {'id': eid, 'comp': 'ita', 'season': '2526', 'player_id': pid,
                'position': 'Central midfielder', 'player_name': f'Player {pid}',
                'last_team': 'Club', 'minutes': 627, 'priority': 'Normal',
                'status': 'Monitoring', 'notes': ''}

    def selectbox(self, label, options, **kwargs):
        if label == 'Active watchlist':
            self.labels.append([kwargs['format_func'](i) for i in options])
        return self.st.session_state[kwargs['key']]

    def render(self):
        self.ui.watchlists_page(None, self.profiles, self.picker, MagicMock(), MagicMock(), MagicMock(), Path.cwd())

    def assert_count(self, n):
        self.st.caption.assert_any_call(f'{n} saved profiles in this watchlist')
        self.st.subheader.assert_any_call(f'Midfield — {n} saved profiles')

    def test_add_refreshes_count_without_changing_list(self):
        self.render()
        self.assert_count(1)
        def add(*args):
            self.rows[1].append(self.entry(12, 102))
            return {'id': 12}
        self.store.add.side_effect = add
        self.st.button.side_effect = lambda *a, **k: k.get('key') == 'wl_add_commit'
        with self.assertRaises(RerunRequested):
            self.render()
        self.st.button.side_effect = None
        self.st.button.return_value = False
        self.render()
        self.assert_count(2)
        self.assertEqual(self.st.session_state['wl_selected'], 1)
        self.assertEqual(self.labels, [['Midfield','Other']]*3)
        self.store.add.assert_called_once()

    def test_switch_lists_uses_current_count_and_stable_labels(self):
        self.render()
        self.rows[1].append(self.entry(12, 102))
        self.st.session_state['wl_selected'] = 2
        self.render()
        self.st.caption.assert_any_call('0 saved profiles in this watchlist')
        self.st.subheader.assert_any_call('Other — 0 saved profiles')
        self.st.session_state['wl_selected'] = 1
        self.render()
        self.assert_count(2)
        self.assertEqual(self.labels, [['Midfield','Other']]*3)

    def test_duplicate_save_does_not_increment_count(self):
        self.store.add.return_value = None
        self.st.button.side_effect = lambda *a, **k: k.get('key') == 'wl_add_commit'
        with self.assertRaises(RerunRequested):
            self.render()
        self.st.button.side_effect = None
        self.st.button.return_value = False
        self.render()
        self.assert_count(1)
        self.st.success.assert_called_with('Profile already saved; existing notes preserved.')


if __name__ == '__main__':
    unittest.main()
