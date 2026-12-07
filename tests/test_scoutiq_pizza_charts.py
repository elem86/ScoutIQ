import unittest
import numpy as np
import pandas as pd
from src.scoutiq_pizza_charts import align_pizza_tables, pizza_figure, percentile_color


def table(ids, values):
    return pd.DataFrame({'Feature ID':ids,'Feature':['Metric '+str(i) for i in ids],
                         'Percentile':values})


class PizzaTests(unittest.TestCase):
    def test_same_axis_order(self):
        a,b=align_pizza_tables([table(['a','b','c'],[0,50,100]),table(['c','a','b'],[80,20,40])])
        self.assertEqual(a['Feature ID'].tolist(),['a','b','c'])
        self.assertEqual(b.Percentile.tolist(),[20.,40.,80.])
    def test_only_shared_valid_axes(self):
        out=align_pizza_tables([table(['a','b','c','d','e','f'],[0,10,20,30,40,50]),table(['f','a','b','c','d'],[90,0,pd.NA,np.inf,101])])
        self.assertEqual(out[0]['Feature ID'].tolist(),['a','f'])
        self.assertEqual(out[1].Percentile.tolist(),[0.,90.])
    def test_nullable_dtypes(self):
        t=table(['a','b','c'],pd.array([0,pd.NA,100],dtype='Float64'))
        self.assertEqual(align_pizza_tables([t])[0].Percentile.tolist(),[0.,100.])
    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError): align_pizza_tables([table(['a','a'],[1,2])])
    def test_empty_no_fake_axes(self):
        self.assertEqual(align_pizza_tables([]),[])
        self.assertTrue(align_pizza_tables([table([],[])])[0].empty)
    def test_five_profiles(self):
        out=align_pizza_tables([table(['a','b','c'],[i,50,100]) for i in range(5)])
        self.assertEqual(len(out),5)
        self.assertTrue(all(t['Feature ID'].tolist()==['a','b','c'] for t in out))
    def test_no_chart_under_three_axes(self):
        with self.assertRaises(ValueError): pizza_figure(table(['a','b','c'],[0,np.nan,100]))
    def test_fixed_scale_and_exact_values(self):
        fig=pizza_figure(table(['a','b','c'],[0,42.5,100]),'A player')
        self.assertEqual(list(fig.layout.polar.radialaxis.range),[0,100])
        self.assertEqual(list(fig.data[1].r),[0.,42.5,100.])
        self.assertEqual(list(fig.data[0].r),[100,100,100])
        self.assertIn('42.5',fig.layout.polar.angularaxis.ticktext[1])
        self.assertEqual(fig.layout.barmode,'overlay')
        self.assertEqual(len(fig.data[1].theta),3)
    def test_polar_bars_start_at_zero(self):
        fig=pizza_figure(table(['a','b','c','d'],[0,24.9,75,100]))
        for trace in fig.data[:2]:
            self.assertEqual(trace.type,'barpolar')
            self.assertEqual(trace.base,0)
        self.assertEqual(list(fig.data[1].r),[0.,24.9,75.,100.])
    def test_no_mutation(self):
        t=table(['a','b','c'],[20,40,60]); before=t.copy(deep=True)
        pizza_figure(t); pd.testing.assert_frame_equal(t,before)
    def test_colors_are_numeric_bands(self):
        self.assertEqual(percentile_color(0),percentile_color(24.99))
        self.assertNotEqual(percentile_color(24.99),percentile_color(25))
        self.assertNotEqual(percentile_color(74.99),percentile_color(75))
        for v in [-1,101,np.nan,np.inf]:
            with self.assertRaises(ValueError): percentile_color(v)
    def test_safe_html_label(self):
        t=table(['a','b','c'],[20,40,60]); t.loc[0,'Feature']='A < B'
        fig=pizza_figure(t)
        self.assertIn('&lt;',fig.layout.polar.angularaxis.ticktext[0])

if __name__=='__main__': unittest.main()
