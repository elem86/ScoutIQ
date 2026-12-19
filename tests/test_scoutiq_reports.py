"""PDF reports use supplied calculated values; all fixtures are fictional."""
import unittest
import pandas as pd
import numpy as np
from pathlib import Path
from src.scoutiq_reports import (player_report, comparison_report, shortlist_report,
    _radar, _metric_rows, _total_values, report_filename, number)


def profile(pid=1, season='2526', minutes=627, role='Attacking midfielder'):
    return pd.Series(dict(comp='ita',season=season,player_id=pid,
        position_group_observed=role,primary_position=role,season_start=2000+int(season[:2]),
        player='Example midfielder '+str(pid),profile_last_team='Fictional FC',minutes=minutes,
        age_accepted=24,archetype='Example cluster',assignment_warning='None',role_shift_warning='None'))


def metrics(missing=False):
    return pd.DataFrame([dict(zip(['Feature ID','Feature','Source feature value','Percentile','Benchmark n','Interpretation'],row))
        for row in [('xg_p90','xG / 90',.23,76,100,'Context-dependent'),('xa_p90','xA / 90',.15,65,100,'Context-dependent'),
                    ('passes_p90','Passes / 90',40.2,85,100,'Context-dependent'),('key_passes_p90','Key passes / 90',1.7,66,100,'Context-dependent'),
                    ('goals_p90','Goals / 90',.28,80,100,'Context-dependent'),('assists_p90','Assists / 90',.14,np.nan if missing else 40,100,'Context-dependent')]])

TOTALS=dict(goals=2,assists=1,xg=1.5,xa=.9)
USAGE=pd.DataFrame({'Position':['Central midfielder','Attacking midfielder','Winger'],'Minutes':[1000,627,180],'Share (%)':[55.3,34.7,10.]})
ENTRY=dict(player_name='Example midfielder 1',comp='ita',season='2526',player_id=1,position='Attacking midfielder',last_team='Fictional FC',minutes=627,priority='High',status='Monitoring',notes='Example observations only. <Check> & follow up.')

class ReportTests(unittest.TestCase):
    def assert_pdf(self, data):
        self.assertTrue(data.startswith(b'%PDF-'));self.assertIn(b'%%EOF',data[-30:]);self.assertGreater(len(data),1000)
    def test_profile_pdf(self):
        self.assert_pdf(player_report(profile(),TOTALS,metrics(),USAGE,ml_ready=False,notes='Fictional <note> & test'))
    def test_recommendations_pdf(self):
        recs=pd.DataFrame([dict(rank=1,player='Example candidate',profile_last_team='Fictional Athletic',comp='ita',season_start=2025,minutes=950,distance=.432)])
        self.assert_pdf(player_report(profile(),TOTALS,metrics(),USAGE,ml_ready=True,recommendations=recs,recommendation_note='Same season; 900+ minutes.'))
    def test_missing_metrics_and_totals(self):
        empty=metrics().iloc[:0];self.assert_pdf(player_report(profile(),{},empty,None,ml_ready=False))
        self.assertEqual(_total_values({'goals':0,'assists':None}),['0','—','—','—','—'])
        self.assertEqual(number(np.inf),'—')
    def test_comparison_limited_and_reordered_metrics(self):
        a=metrics();b=metrics(True).iloc[::-1];chart,ids=_radar([a,b],['A','B'])
        self.assertIsNotNone(chart);self.assertNotIn('assists_p90',ids)
        rows=list(_metric_rows([a,b],ids));self.assertEqual(len(rows),6)
        self.assertEqual(rows[0][2],rows[0][5])
        self.assert_pdf(comparison_report(profile(),profile(2,minutes=400),TOTALS,TOTALS,a,b,ready_a=False,ready_b=False))
    def test_comparison_reject_same_or_cross_role(self):
        for b in [profile(),profile(2,role='Central midfielder')]:
            with self.assertRaises(ValueError):comparison_report(profile(),b,TOTALS,TOTALS,metrics(),metrics(),ready_a=False,ready_b=False)
    def test_same_player_different_seasons(self):
        self.assert_pdf(comparison_report(profile(),profile(season='2425'),TOTALS,TOTALS,metrics(),metrics(),ready_a=True,ready_b=True,distance=.85))
    def test_shortlist_long_notes_and_empty(self):
        self.assert_pdf(shortlist_report('Example shortlist',[]))
        self.assert_pdf(shortlist_report('Example shortlist',[dict(ENTRY,notes='Long observation & <tag> ' * 400),dict(ENTRY,position='Winger',minutes=180)]))
    def test_safe_filename(self):
        self.assertEqual(report_filename('../../example'),'ScoutIQ_example.pdf')
    def test_integration_hooks(self):
        root=Path(__file__).resolve().parents[1]
        app=(root/'streamlit_app_v4.py').read_text(encoding='utf-8');ui=(root/'src/scoutiq_watchlists_ui.py').read_text(encoding='utf-8')
        self.assertIn('profile_report_panel(engine,q,raw,scouting,ml_ready',app)
        self.assertIn('comparison_report_panel(engine,q1,q2,raw,scout1,scout2,ready1,ready2,root=ROOT)',app)
        self.assertIn('shortlist_report_panel(active,entries,engine,raw_loader,usage_loader,root)',ui)

if __name__=='__main__':unittest.main()
