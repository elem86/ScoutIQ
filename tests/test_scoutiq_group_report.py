"""Regression coverage for named radar axes and position-group PDF comparisons."""
import ast
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
from reportlab.graphics.shapes import String, Polygon
from src.scoutiq_reports import (_radar, _group_comparison_story, _group_names,
                                  shortlist_report, RADAR_COLORS)
from src.scoutiq_nine_role_app_support import profile_key
from test_scoutiq_reports import profile, metrics, TOTALS, USAGE, ENTRY


def detail(row, frame=None):
    return dict(row=row, metrics=metrics() if frame is None else frame,
                totals=TOTALS, usage=USAGE, ready=False)


class GroupReportTests(unittest.TestCase):
    def test_named_axes(self):
        chart,ids=_radar([metrics()],['Example'])
        labels=[x.text for x in chart.contents if isinstance(x,String)]
        for label in metrics().Feature: self.assertIn(label,labels)
        self.assertFalse(any(x.isdigit() for x in labels))
        self.assertEqual(ids,list(metrics()['Feature ID']))

    def test_three_profiles_aligned(self):
        a=metrics(); b=metrics(True).iloc[::-1]; c=metrics().iloc[1:]
        chart,ids=_radar([a,b,c],['Alpha','Beta','Gamma'])
        self.assertEqual(ids,list(a['Feature ID'])[1:-1])
        series=[x for x in chart.contents if isinstance(x,Polygon) and x.strokeColor in RADAR_COLORS]
        self.assertEqual(len(series),3)
        self.assertEqual(len({x.strokeColor for x in series}),3)
        self.assertEqual(series[0].points,series[1].points)
        self.assertEqual(series[0].points,series[2].points)

    def test_insufficient_or_empty_shared_axes(self):
        self.assertEqual(_radar([metrics(),metrics().iloc[:2]],['A','B']),(None,[]))
        self.assertEqual(_radar([metrics(),pd.DataFrame()],['A','B']),(None,[]))

    def test_group_names_duplicate_seasons(self):
        names=_group_names([detail(profile()),detail(profile(season='2425')),detail(profile(2))])
        self.assertEqual(len(set(names)),3)
        self.assertIn('2025/26',names[0]);self.assertIn('2024/25',names[1])

    def test_group_rejects_mixed_roles(self):
        with self.assertRaises(ValueError):
            _group_comparison_story([detail(profile()),detail(profile(2,role='Winger'))])

    def test_shortlist_three_together(self):
        rows=[profile(i) for i in range(1,4)]+[profile(4,role='Winger')]
        entries=[dict(ENTRY,player_id=r.player_id,player_name=r.player,position=r.primary_position) for r in rows]
        details={profile_key(r):detail(r) for r in rows}
        with patch('src.scoutiq_reports._group_comparison_story',wraps=_group_comparison_story) as grouped:
            pdf=shortlist_report('Example',entries,details=details,compare=True)
            self.assertTrue(pdf.startswith(b'%PDF')); self.assertEqual(grouped.call_count,1)
            self.assertEqual([d['row'].player_id for d in grouped.call_args.args[0]],[1,2,3])

    def test_large_group_batches_without_omissions(self):
        rows=[profile(i) for i in range(1,8)]
        entries=[dict(ENTRY,player_id=r.player_id,player_name=r.player) for r in rows]
        with patch('src.scoutiq_reports._group_comparison_story',wraps=_group_comparison_story) as grouped:
            shortlist_report('Example',entries,details={profile_key(r):detail(r) for r in rows},compare=True)
            batches=[call.args[0] for call in grouped.call_args_list]
            self.assertEqual([len(x) for x in batches],[4,3])
            self.assertEqual([d['row'].player_id for batch in batches for d in batch],list(range(1,8)))

    def test_percentile_display_only(self):
        # Execute the actual helper without importing the full Streamlit application.
        tree=ast.parse((Path(__file__).resolve().parents[1]/'streamlit_app_v4.py').read_text(encoding='utf-8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='show_table')
        st=MagicMock(); namespace={'st':st,'pd':pd}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),'<show_table>','exec'),namespace)
        frame=pd.DataFrame({'Percentile':[14.706], 'A · percentile':[2.206], 'Source feature value':[.13456], 'Benchmark n':[68]})
        namespace['show_table'](frame)
        self.assertEqual(st.column_config.NumberColumn.call_count,2)
        self.assertEqual(st.column_config.NumberColumn.call_args.kwargs['format'],'%.1f')
        self.assertEqual(set(st.dataframe.call_args.kwargs['column_config']),{'Percentile','A · percentile'})
        self.assertEqual(frame.Percentile.iloc[0],14.706)
