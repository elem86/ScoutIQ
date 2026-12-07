import ast
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from src.scoutiq_history import multi_trend_figure

M='interceptions_p90'; T='tackles_won_p90'; A='pass_accuracy_pct_benchmark'; G='goals'
METRICS=[M,T,A,G]

class MultiMetricTrendTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for comp,year,base in [('ita',2022,1),('ita',2024,2),('eng',2024,3)]:
            r=dict(comp=comp,season_start=year,minutes=900)
            for i,m in enumerate(METRICS):
                r[m]=base+i if m!=A else 70+base
                r['pct__'+m]=20*base+i
                r['n__'+m]=100+i
            rows.append(r)
        self.h=pd.DataFrame(rows)
        self.h.loc[1,T]=np.nan; self.h.loc[1,'pct__'+T]=np.nan
        self.labels={M:'Interceptions / 90',T:'Tackles won / 90',A:'Pass accuracy (%)',G:'Goals (total)'}
    def test_same_units_overlay(self):
        f=multi_trend_figure(self.h,[M,T],labels=self.labels)
        self.assertEqual(len(f.data),4)
        self.assertEqual({t.yaxis for t in f.data},{'y'})
        self.assertEqual(f.layout.yaxis.title.text,'Per 90 minutes')
        self.assertEqual({t.legendgroup for t in f.data},{M,T})
        self.assertEqual(f.layout.legend.groupclick,'togglegroup')
    def test_mixed_units_separate(self):
        f=multi_trend_figure(self.h,METRICS,labels=self.labels)
        self.assertEqual([f.layout.yaxis.title.text,f.layout.yaxis2.title.text,f.layout.yaxis3.title.text],['Per 90 minutes','Percentage (%)','Season total'])
        self.assertEqual(tuple(f.layout.yaxis2.range),(0,100))
        self.assertEqual([t.yaxis for t in f.data],['y']*4+['y2']*2+['y3']*2)
    def test_independent_scales_optional(self):
        f=multi_trend_figure(self.h,[M,T],labels=self.labels,separate_scales=True)
        self.assertEqual([t.yaxis for t in f.data],['y','y','y2','y2'])
        self.assertEqual(f.layout.yaxis.title.text,self.labels[M])
        self.assertEqual(f.layout.yaxis2.title.text,self.labels[T])
    def test_percentiles_always_shared_and_color_parity(self):
        raw=multi_trend_figure(self.h,METRICS,labels=self.labels)
        pct=multi_trend_figure(self.h,METRICS,percentile=True,labels=self.labels,separate_scales=True)
        self.assertEqual(len(pct.data),8); self.assertEqual({t.yaxis for t in pct.data},{'y'})
        self.assertEqual(tuple(pct.layout.yaxis.range),(0,100))
        self.assertEqual([(t.name,t.line.color,t.line.dash,t.legendgroup) for t in raw.data],[(t.name,t.line.color,t.line.dash,t.legendgroup) for t in pct.data])
        self.assertEqual(len({t.line.color for t in pct.data}),4)
    def test_gaps_and_competition_lines(self):
        f=multi_trend_figure(self.h,[M,T],labels=self.labels)
        self.assertTrue(all(not t.connectgaps for t in f.data))
        self.assertEqual(list(f.data[1].x),[2022,2023,2024])
        self.assertEqual(f.data[1].y[0],1); self.assertTrue(np.isnan(f.data[1].y[1])); self.assertEqual(f.data[1].y[2],2)
        self.assertTrue(np.isnan(f.data[3].y[2])); self.assertNotEqual(f.data[0].line.dash,f.data[1].line.dash)
        self.assertEqual(f.data[1].customdata[0][1],900)
    def test_single_metric_and_season(self):
        f=multi_trend_figure(self.h.iloc[:1],[M],labels=self.labels)
        self.assertEqual(len(f.data),1); self.assertEqual(f.data[0].name,self.labels[M]); self.assertEqual(list(f.data[0].y),[1])
    def test_six_metrics_and_input_unchanged(self):
        h=self.h.copy(); ms=METRICS+['goals_p90','assists_p90']
        for m in ms[-2:]: h[m]=1; h['pct__'+m]=50; h['n__'+m]=10
        before=h.copy(deep=True); f=multi_trend_figure(h,ms,percentile=True)
        self.assertEqual(len(f.data),12); self.assertEqual(len({t.line.color for t in f.data}),6)
        pd.testing.assert_frame_equal(h,before)
    def test_invalid_and_empty(self):
        self.assertEqual(len(multi_trend_figure(self.h.iloc[:0],[M]).data),0)
        for ms in ([],['not_registered'],METRICS+['goals_p90','assists_p90','xg_p90']):
            with self.assertRaises(ValueError): multi_trend_figure(self.h,ms)
        with self.assertRaises(ValueError): multi_trend_figure(pd.concat([self.h,self.h]),[M])
        with self.assertRaises(ValueError): multi_trend_figure(self.h.drop(columns=M),[M])
    def test_ui_passes_full_selection(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'src/scoutiq_history_ui.py').read_text(encoding='utf-8'))
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='multi_trend_figure']
        self.assertEqual(len(calls),2)
        self.assertTrue(all(isinstance(n.args[1],ast.Name) and n.args[1].id=='metrics' for n in calls))
        self.assertNotIn('Metric to plot',[n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)])

if __name__=='__main__': unittest.main()
