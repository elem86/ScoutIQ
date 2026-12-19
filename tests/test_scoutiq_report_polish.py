"""PDF presentation and full-shortlist regression tests, using fictional data."""
import unittest
from unittest.mock import patch
from reportlab.graphics.shapes import String
from src.scoutiq_reports import _radar, comparison_report, shortlist_report
from src.scoutiq_nine_role_app_support import profile_key, comparison_names
from test_scoutiq_reports import profile, metrics, TOTALS, USAGE, ENTRY

class PolishTests(unittest.TestCase):
    def detail(self,row):
        return dict(row=row,totals=TOTALS,metrics=metrics(),usage=USAGE,ready=False)
    def test_legend_names(self):
        a,b=profile(),profile(2)
        names=comparison_names(a,b)
        drawing,_=_radar([metrics(),metrics()],names)
        labels=[x.text for x in drawing.contents if isinstance(x,String)]
        self.assertTrue(all(n in labels for n in names));self.assertNotIn('Profile A',labels)
    def test_same_name_season_legend(self):
        a,b=profile(),profile(season='2425');names=comparison_names(a,b)
        self.assertNotEqual(*names)
        drawing,_=_radar([metrics(),metrics()],names)
        labels=' '.join(x.text for x in drawing.contents if isinstance(x,String))
        self.assertIn('2025/26',labels);self.assertIn('2024/25',labels)
    def test_comparison_named_headers(self):
        a,b=profile(),profile(2)
        with patch('src.scoutiq_reports._build',side_effect=lambda title,kind,story:story):
            story=comparison_report(a,b,TOTALS,TOTALS,metrics(),metrics(),ready_a=False,ready_b=False)
        table=next(x for x in story if getattr(x,'repeatRows',0)==2)
        self.assertEqual(table._cellvalues[0][1].getPlainText(),a.player)
        self.assertEqual(table._cellvalues[0][4].getPlainText(),b.player)
    def test_shortlist_details_same_role(self):
        a,b,c=profile(),profile(2),profile(3,role='Winger')
        entries=[ENTRY,dict(ENTRY,player_id=2,player_name=b.player),dict(ENTRY,player_id=3,position='Winger',player_name=c.player),dict(ENTRY,player_id=4,player_name='Missing profile')]
        details={profile_key(row):self.detail(row) for row in (a,b,c)}
        with patch('src.scoutiq_reports._group_comparison_story',wraps=__import__('src.scoutiq_reports',fromlist=['_group_comparison_story'])._group_comparison_story) as comparison:
            pdf=shortlist_report('Example detailed shortlist',entries,details=details,compare=True)
            self.assertTrue(pdf.startswith(b'%PDF')); self.assertEqual(comparison.call_count,1)
            self.assertEqual(profile_key(comparison.call_args.args[0][0]['row']),profile_key(a))
            self.assertEqual(profile_key(comparison.call_args.args[0][1]['row']),profile_key(b))
    def test_reject_wrong_identity(self):
        a,b=profile(),profile(2)
        with self.assertRaises(ValueError): shortlist_report('Wrong', [ENTRY],details={profile_key(a):self.detail(b)})
    def test_compact_and_empty(self):
        for entries in ([],[ENTRY]):
            self.assertTrue(shortlist_report('Compact',entries).startswith(b'%PDF'))
        self.assertTrue(shortlist_report('Empty',[],details={},compare=True).startswith(b'%PDF'))
