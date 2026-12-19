"""Synthetic, source-independent tests for Notebook 20 integration package.
Run from the ScoutIQ project root via: python -m unittest discover -s tests -p 'test_scoutiq*.py' -v
"""
import unittest
import numpy as np
import pandas as pd

from src.scoutiq_nine_role_similarity import (
    NineRoleSimilarityEngine, SearchFilters, install_winger_union, assert_saved_unaffected_rankings, ARCHETYPES, ROLE, RKEY
)


class NineRoleEngineTests(unittest.TestCase):
    @staticmethod
    def small_engine():
        rows = []
        for pid, role, season, start, mins, age, z in [
            (1,'Winger','2425',2024,1100,21,0.),
            (1,'Centre-back','2425',2024,1200,21,2.),
            (2,'Winger','2425',2024,1100,22,1.),
            (2,'Winger','2526',2025,1150,23,1.5),
            (3,'Winger','2526',2025,1400,np.nan,2.),
            (4,'Winger','2526',2025,1200,22,3.),
        ]:
            rows.append(dict(comp='eng',season=season,player_id=pid,
                             position_group_observed=role,primary_position=role,
                             season_start=start,minutes=mins,split='holdout',
                             recruitment_excluded=pid==4,age_accepted=age,
                             age_estimated_lower=20 if pid==3 else age,
                             age_estimated_upper=24 if pid==3 else age,
                             player=f'Person {pid}',profile_last_team='Example FC',
                             career_status='Unknown',birth_date_status='Estimated',
                             cluster_id=0,archetype='Example',assignment_warning='None',
                             role_shift_warning='None',z__a=z,z__b=z/2))
        registry = pd.DataFrame([{'primary_position':role,'matrix_column':f,'weight':.5}
                                 for role in ['Winger','Centre-back'] for f in ['z__a','z__b']])
        return NineRoleSimilarityEngine(pd.DataFrame(rows),registry)

    def test_explicit_role_reference(self):
        e=self.small_engine()
        self.assertEqual(e.reference('eng','2425',1,'Winger').primary_position,'Winger')
        self.assertEqual(e.reference('eng','2425',1,'Centre-back').primary_position,'Centre-back')
        with self.assertRaises((KeyError,TypeError)):
            e.reference('eng','2425',1)  # role is compulsory
        with self.assertRaises(KeyError):
            e.reference('eng','2425',1,'Defensive midfielder')

    def test_role_boundary_and_dedup(self):
        e=self.small_engine()
        cfg=SearchFilters(season_min=2024,season_max=2025,min_minutes=900,top_k=10)
        result=e.search('eng','2425',1,'Winger',cfg)
        self.assertEqual(result.eligible_count,2)
        self.assertEqual(set(result.recommendations.player_id),{2,3})
        self.assertNotIn(1,result.recommendations.player_id.tolist())
        self.assertEqual(int(result.recommendations.loc[result.recommendations.player_id.eq(2),'season_start'].iloc[0]),2025)
        self.assertEqual(len(result.explanations),4)
        self.assertTrue(np.allclose(result.explanations.groupby('rank').distance_contribution.sum(),1))

    def test_age_filter_after_eligibility(self):
        e=self.small_engine()
        strict=SearchFilters(season_min=2024,season_max=2025,min_minutes=900,max_age=22)
        maybe=SearchFilters(season_min=2024,season_max=2025,min_minutes=900,max_age=22,allow_uncertain=True)
        a=e.search('eng','2425',1,'Winger',strict)
        self.assertEqual(a.recommendations.player_id.tolist(),[2])
        self.assertEqual(a.recommendations.season.iloc[0],'2425')
        b=e.search('eng','2425',1,'Winger',maybe)
        self.assertEqual(set(b.recommendations.player_id),{2,3})

    def test_reject_duplicate_four_part_key(self):
        e=self.small_engine()
        dup=pd.concat([e._index,e._index.iloc[[0]]],ignore_index=True)
        with self.assertRaisesRegex(ValueError,'four-part'):
            NineRoleSimilarityEngine(dup,e._registry)

    def test_distance_explanation(self):
        e=self.small_engine()
        q=e.reference('eng','2425',1,'Winger')
        r=e.search('eng','2425',1,'Winger',SearchFilters(season_min=2024,season_max=2025))
        hit=r.recommendations.iloc[0]
        expected=np.sqrt(((hit['z__a']-q['z__a'])**2+(hit['z__b']-q['z__b'])**2)/2)
        self.assertAlmostEqual(hit.distance,expected)


class WingerReleaseConstructionTests(unittest.TestCase):
    def test_merge_11_features_and_preserve_eight_roles(self):
        # Synthetic 24,589 keys using the exact *expected counts* as guards.
        roles=['Centre-back','Full-back','Goalkeeper','Central midfielder','Defensive midfielder',
               'Attacking midfielder','Wide defensive role','Striker']
        others=['train']*12297+['holdout']*2343+['emerging']*6415
        wing=['train']*1797+['holdout']*285+['emerging']*1452
        splits=others+wing
        labels=[roles[i%8] for i in range(len(others))]+['Winger']*len(wing)
        n=len(splits)
        starts=[2023 if x=='train' else 2024 if x=='holdout' else 2025 for x in splits]
        sample=pd.DataFrame(dict(comp=['eng']*n,season=['2324' if x==2023 else '2425' if x==2024 else '2526' for x in starts],
            player_id=np.arange(n),position_group_observed=labels,primary_position=labels,
            split=splits,season_start=starts,minutes=[1000 if s!='emerging' else 500 for s in splits],
            cluster_id=np.zeros(n,dtype=int),archetype=['Before']*n,archetype_description=['Old']*n,
            archetype_review_required=[False]*n))
        for j in range(8): sample[f'z__f{j}']=float(j)
        old_wide=sample.loc[sample.primary_position.eq('Winger')]
        challenger=old_wide[RKEY+['minutes','split','season_start']].copy()
        for j in range(11):challenger[f'z__f{j}']=np.arange(len(challenger),dtype=float)*0.0001+j
        registry=[]
        for k,r in enumerate(roles):
            nf=8 if k<4 else 7
            registry.extend(dict(primary_position=r,matrix_column=f'z__f{j}',weight=1/nf) for j in range(nf))
        registry.extend(dict(primary_position='Winger',matrix_column=f'z__f{j}',weight=1/8) for j in range(8))
        merged, reg=install_winger_union(sample,pd.DataFrame(registry),challenger)
        self.assertEqual(len(merged),24589)
        self.assertEqual(len(reg),71)
        self.assertEqual(len(reg.loc[reg.primary_position.eq('Winger')]),11)
        self.assertTrue(merged.loc[merged.primary_position.eq('Winger'),'archetype'].eq(ARCHETYPES[0][0]).all())
        other_before=sample.loc[sample.primary_position.ne('Winger')]
        other_after=merged.loc[merged.primary_position.ne('Winger')]
        np.testing.assert_array_equal(other_before[['z__f0','z__f1']],other_after[['z__f0','z__f1']])
        np.testing.assert_allclose(merged.loc[merged.primary_position.eq('Winger'),'z__f10'],challenger.z__f10)
        self.assertEqual(reg.groupby('primary_position').weight.sum().round(10).unique().tolist(),[1.])

    def test_missing_11_feature_vector_is_rejected(self):
        e=NineRoleEngineTests.small_engine()
        bad=e._index.copy()
        bad.loc[0,'z__a']=np.nan
        with self.assertRaisesRegex(ValueError,'Nonfinite'):
            NineRoleSimilarityEngine(bad,e._registry)




class SavedRankingParityTests(unittest.TestCase):
    def sample(self):
        return pd.DataFrame([
            {'query_id':'eng:2526:12:Centre-back', 'rank':1,'player_id':42,'comp':'eng','season':'2526',ROLE:'Centre-back','distance':0.15},
            {'query_id':'eng:2526:12:Centre-back', 'rank':2,'player_id':43,'comp':'ita','season':'2425',ROLE:'Centre-back','distance':0.29},
        ])

    def test_dtype_only_difference_does_not_trigger_false_failure(self):
        # Same actual rank and candidate, but Parquet nullable integer dtype vs CSV int64.
        old = self.sample()
        new = self.sample().astype({'rank':'Int64','player_id':'Int64'})
        self.assertFalse(old[['query_id','rank','player_id']].equals(new[['query_id','rank','player_id']]))
        self.assertEqual(assert_saved_unaffected_rankings(old,new),2)

    def test_actual_rank_reversal_still_fails(self):
        old = self.sample()
        new = self.sample()
        new.loc[0,'player_id']=999
        with self.assertRaisesRegex(ValueError,'genuinely changed'):
            assert_saved_unaffected_rankings(old,new)

    def test_actual_distance_change_still_fails(self):
        old = self.sample()
        new = self.sample()
        new.loc[0,'distance']=0.2
        with self.assertRaises(AssertionError):
            assert_saved_unaffected_rankings(old,new)

    def test_same_id_other_season_still_fails(self):
        old = self.sample()
        new = self.sample()
        new.loc[1,'season']='2526'
        with self.assertRaisesRegex(ValueError,'genuinely changed'):
            assert_saved_unaffected_rankings(old,new)


if __name__ == '__main__':
    unittest.main()
