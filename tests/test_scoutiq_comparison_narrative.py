"""Regression tests for offline comparative reports and individual-first shortlists."""
from unittest import TestCase
from unittest.mock import patch
from dataclasses import replace
from src.scoutiq_reports import comparison_report, comparison_observations, shortlist_report
from src.scoutiq_written_reports import WrittenAssessment, SECTIONS, ReportUnavailable
from src.scoutiq_nine_role_app_support import profile_key
from test_scoutiq_reports import profile, metrics, TOTALS, USAGE, ENTRY


def assessment(row, marker):
    return WrittenAssessment(profile_key(row),float(row.minutes),'Emerging',
        {key:f'{marker}: {label}' for key,label in SECTIONS},
        (dict(metric='xa_p90',label='xA / 90',value=.15,percentile=65,peers=100),),(),marker)


def paragraphs(story):
    return '\n'.join(x.getPlainText() for x in story if hasattr(x,'getPlainText'))


class ComparativeNarrativeTests(TestCase):
    def pair(self, **kwargs):
        a,b=profile(),profile(season='2425')
        return comparison_report(a,b,TOTALS,TOTALS,metrics(),metrics(),ready_a=False,ready_b=False,**kwargs)

    def test_both_exact_assessments_and_season_labels(self):
        a,b=profile(),profile(season='2425')
        aa,bb=assessment(a,'First synthetic'),assessment(b,'Second synthetic')
        with patch('src.scoutiq_reports._build',side_effect=lambda title,kind,story:story):
            story=self.pair(include_written=True,assessment_a=aa,assessment_b=bb)
        narrative=paragraphs(story)
        self.assertIn('Written comparative statistical assessment',narrative)
        self.assertIn('First synthetic: Statistical strengths',narrative)
        self.assertIn('Second synthetic: Statistical strengths',narrative)
        self.assertIn('2025/26',narrative);self.assertIn('2024/25',narrative)
        self.assertEqual(narrative.count('Supporting evidence for the written assessment'),2)
        self.assertIn('comparisons are preliminary',narrative)
        self.assertTrue(self.pair(include_written=True,assessment_a=aa,assessment_b=bb).startswith(b'%PDF'))

    def test_wrong_identity_rejected(self):
        with self.assertRaises(ReportUnavailable):
            self.pair(include_written=True,assessment_a=assessment(profile(2),'Wrong'))
        with self.assertRaises(ReportUnavailable):
            self.pair(include_written=True,assessment_b=assessment(profile(),'Wrong season'))

    def test_missing_assessment_does_not_prevent_comparison(self):
        with patch('src.scoutiq_reports._build',side_effect=lambda title,kind,story:story):
            story=self.pair(include_written=True,assessment_a=assessment(profile(),'Available'))
            compact=self.pair(include_written=False)
        self.assertIn('Stored assessment unavailable for this exact profile',paragraphs(story))
        self.assertIn('Available: Player overview',paragraphs(story))
        self.assertNotIn('Written comparative statistical assessment',paragraphs(compact))
        self.assertTrue(self.pair(include_written=True).startswith(b'%PDF'))

    def test_metric_alignment_and_missing_values(self):
        a,b=metrics(),metrics().iloc[::-1].copy()
        b.loc[b['Feature ID']=='xg_p90','Percentile']=10
        b.loc[b['Feature ID']=='xa_p90','Percentile']=0
        b.loc[b['Feature ID']=='xa_p90','Benchmark n']=9
        b.loc[b['Feature ID']=='passes_p90','Percentile']=0
        b.loc[b['Feature ID']=='passes_p90','Source feature value']=float('nan')
        lines=comparison_observations(a,b,['First','Second'])
        self.assertEqual(len(lines),1)
        self.assertIn('xG / 90',lines[0]);self.assertIn('66.0 percentile points',lines[0]);self.assertIn('0.230 (percentile 10.0)',lines[0])
        self.assertEqual(comparison_observations(a,a,['First','Second']),[])
        self.assertEqual(comparison_observations(a,b.iloc[:0],['First','Second']),[])

    def test_shortlist_individuals_before_groups_and_notes(self):
        rows=[profile(1),profile(2),profile(3,role='Winger')]
        entries=[dict(ENTRY,player_id=r.player_id,player_name=r.player,position=r.primary_position) for r in rows]
        details={profile_key(r):dict(row=r,totals=TOTALS,metrics=metrics(),usage=USAGE,ready=False,assessment=assessment(r,'Unique '+str(r.player_id))) for r in rows}
        with patch('src.scoutiq_reports._build',side_effect=lambda title,kind,story:story):
            story=shortlist_report('Test',entries,details=details,compare=True)
        narrative=paragraphs(story)
        group=narrative.index('Same-position shortlist comparisons')
        for i in range(1,4): self.assertLess(narrative.index(f'Unique {i}: Player overview'),group)
        self.assertLess(group,narrative.index('Saved scouting observations'))
        self.assertTrue(shortlist_report('Test',entries,details=details,compare=True).startswith(b'%PDF'))
