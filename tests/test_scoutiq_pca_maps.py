import unittest
import numpy as np
import pandas as pd
from src.scoutiq_pca_maps import (ROLE, KEY, validate_role, filter_profiles, map_data,
    cluster_summary, training_diagnostics, verify_projection_match, scatter_figure, profile_key, component_descriptions)
from install_pca_player_maps import patch_app


def fixture(role='Striker', dimensions=3):
    rng = np.random.default_rng(12)
    n=50
    z=rng.normal(size=(n,dimensions))
    z[:40]=(z[:40]-z[:40].mean(axis=0))/z[:40].std(axis=0)
    _,_,vt=np.linalg.svd(z[:40],full_matrices=False)
    pcs=z@vt.T
    df=pd.DataFrame({'comp':['eng']*25+['esp']*25,'season':['2324']*40+['2425']*10,
        'player_id':list(range(n)),ROLE:role,'primary_position':role,'split':['train']*40+['holdout']*5+['emerging']*5,
        'minutes':[1200]*45+[650]*5,'cluster_id':np.arange(n)%2,'archetype':['A','B']*25,
        'player':[f'Player {i}' for i in range(n)],'season_start':[2023]*40+[2024]*10,
        'profile_last_team':'Club','age_accepted':22.,'age_estimated_lower':np.nan,'age_estimated_upper':np.nan,
        'recruitment_excluded':False,'assignment_warning':'None'})
    for j in range(dimensions):
        df[f'z__f{j}']=z[:,j];df[f'pc_{j+1:02}']=pcs[:,j]
    df['pc_99']=np.nan
    reg=pd.DataFrame({'primary_position':role,'matrix_column':[f'z__f{j}' for j in range(dimensions)]})
    return df,reg,vt


class PCAMapTests(unittest.TestCase):
    def setUp(self): self.df,self.reg,self.vt=fixture()
    def test_components_ignore_other_role_columns(self):
        self.assertEqual(validate_role(self.df,'Striker'),['pc_01','pc_02','pc_03'])
    def test_duplicate_profiles_rejected(self):
        with self.assertRaises(ValueError): validate_role(pd.concat([self.df,self.df.iloc[:1]]),'Striker')
    def test_filters_preserve_exact_profiles_and_emerging(self):
        a=filter_profiles(self.df,seasons=['2425'],leagues=['esp'],splits=['emerging'],min_minutes=450)
        self.assertEqual(len(a),5)
        self.assertEqual(len(filter_profiles(self.df,seasons=[])),0)
        self.assertEqual(len(filter_profiles(self.df,min_minutes=900)),45)
    def test_uncertain_age_conservative(self):
        a=self.df.copy();a.loc[0,'age_accepted']=np.nan;a.loc[0,['age_estimated_lower','age_estimated_upper']]=[20,24]
        a.loc[1,'age_accepted']=np.nan;a.loc[1,['age_estimated_lower','age_estimated_upper']]=[20,22]
        a.loc[2,'recruitment_excluded']=True
        ids=filter_profiles(a,max_age=23,exclude_ended=True).player_id.tolist()
        self.assertNotIn(0,ids);self.assertIn(1,ids);self.assertNotIn(2,ids)
    def test_missing_axes_not_zero(self):
        a=self.df.copy();a.loc[0,'pc_01']=np.nan;a.loc[1,'pc_02']=np.inf
        data=map_data(a,'pc_01','pc_02');self.assertEqual(len(data),48)
        a['pc_01']=np.nan;self.assertTrue(map_data(a,'pc_01','pc_02').empty)
    def test_same_axis_rejected(self):
        with self.assertRaises(ValueError): map_data(self.df,'pc_01','pc_01')
    def test_distribution_counts_profiles(self):
        a=cluster_summary(self.df);self.assertEqual(a.profiles.sum(),50);self.assertAlmostEqual(a.profile_share_pct.sum(),100)
    def test_loadings_and_variance_recovered_without_refitting(self):
        v,w,m=training_diagnostics(self.df,self.reg,'Striker')
        np.testing.assert_allclose(w[['pc_01','pc_02','pc_03']].to_numpy(),self.vt.T,atol=1e-9)
        self.assertAlmostEqual(v.explained_pct.sum(),100.)
        self.assertEqual(len(m),2)
    def test_holdout_does_not_change_training_diagnostics(self):
        a=self.df.copy();a.loc[a.split.ne('train'),'pc_01']=1e6
        v,w,m=training_diagnostics(a,self.reg,'Striker')
        expected=training_diagnostics(self.df,self.reg,'Striker')
        for x,y in zip((v,w,m),expected):pd.testing.assert_frame_equal(x,y)
    def test_invalid_weights_fail_closed(self):
        a=self.df.copy();a.loc[0,'pc_01']+=1
        with self.assertRaises(ValueError): training_diagnostics(a,self.reg,'Striker')
    def test_winger_original_eight_feature_space(self):
        a,r,_=fixture('Winger',8);training_diagnostics(a,r,'Winger')
        with self.assertRaises(ValueError):training_diagnostics(a,r.iloc[:-1],'Winger')
    def test_projection_match_detects_changed_coordinates(self):
        verify_projection_match(self.df,self.df.sample(frac=1),'Striker')
        a=self.df.copy();a.loc[0,'pc_02']+=.001
        with self.assertRaises(ValueError):verify_projection_match(self.df,a,'Striker')
    def test_plot_highlights_and_axis_variance(self):
        a=map_data(self.df,'pc_01','pc_02')
        f=scatter_figure(a,'pc_01','pc_02',highlights=[profile_key(a.iloc[0])],variance={'pc_01':40,'pc_02':25})
        self.assertEqual(len(f.data),3);self.assertEqual(len(f.data[-1].x),1)
        self.assertIn('40.0%',f.layout.xaxis.title.text)
    def test_component_description_uses_largest_absolute_coefficients(self):
        v=pd.DataFrame({'component':['pc_01'], 'explained_pct':[42.5]})
        w=pd.DataFrame({'feature':['passes','tackles','shots'], 'pc_01':[.1,-.8,.5]})
        d=component_descriptions(v,w,str.title)['pc_01']
        self.assertEqual(d['label'],'Tackles / Shots · PC1 (42.5% variance)')
        self.assertEqual(d['positive'],['Shots','Passes'])
        self.assertEqual(d['negative'],['Tackles'])
    def test_component_description_missing_or_invalid_not_invented(self):
        v=pd.DataFrame({'component':['pc_01','pc_02'], 'explained_pct':[40,20]})
        w=pd.DataFrame({'feature':['passes','tackles'], 'pc_01':[np.nan,0]})
        self.assertEqual(component_descriptions(v,w,str.title),{})
    def test_plot_uses_descriptive_axis_labels(self):
        a=map_data(self.df,'pc_01','pc_02')
        f=scatter_figure(a,'pc_01','pc_02',axis_labels={'pc_01':'Passing / Tackles · PC1 (40.0% variance)'},variance={'pc_01':40,'pc_02':25})
        self.assertEqual(f.layout.xaxis.title.text,'Passing / Tackles · PC1 (40.0% variance)')
        self.assertIn('25.0%',f.layout.yaxis.title.text)
    def test_installer_preserves_existing_routes_and_is_idempotent(self):
        source="from src.scoutiq_visual_ui import visual_page, extended_profile_panel\n\ndef main():\n    page = st.sidebar.radio('Navigation', ['Overview','Visual analysis', 'Watchlists'], key='nav')\n    if page == 'Visual analysis':\n        visual_page(profiles, raw, open_profile, save_profile_button)\n        return\n"
        out=patch_app(source);self.assertIn("'PCA player maps'",out);self.assertIn('visual_page(profiles, raw',out)
        self.assertEqual(patch_app(out),out)
        with self.assertRaises(ValueError):patch_app('print(1)')

if __name__=='__main__': unittest.main()
