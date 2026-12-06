"""Cross-component examples usable by non-CLI callers, including a GUI."""
from itertools import combinations
import unittest
from unittest.mock import patch
from alchemy_core.brew import Player, brew
from alchemy_core.catalog_access import CatalogAccess, Lens, UnsupportedViewOperation
from alchemy_core.effect_queries import AllOf, Effect, Not, search_ingredients
from alchemy_core.effect_utility import EffectUtilityProfile, score_utility
from alchemy_core.recipe_predicates import recipe_predicate
from alchemy_core.ingredient_graph import build_graph, GraphContext, PropertyProfile
from alchemy_core.recipe_objectives import acquisition_profit
from alchemy_core.recipe_search import search_recipes, total_base_gold_value


class CorePipelineTests(unittest.TestCase):
    def setUp(self):
        self.access=CatalogAccess.from_sqlite()
        self.view=self.access.view().subset(lambda i:i.editor_id in {'Apple','Flour','Breadloaf'})

    def test_query_recipe_graph_cost_pipeline_matches_exhaustive_reference(self):
        ids=tuple(i.ingredient_id for i in search_ingredients(self.view,Effect('REFA')).matches)
        self.assertEqual(len(ids),3)
        graph=build_graph(self.view)
        assignments={fid:{'acquisition.gold':n*3,'acquisition.effort':n+1} for n,fid in enumerate(ids)}
        context=GraphContext(graph,(PropertyProfile('supplied-costs',graph.graph_id,assignments,{}),))
        def objective(recipe):
            return acquisition_profit(context,recipe['selected_ingredient_ids'],
                                      total_base_gold_value(recipe)).value_per_effort
        player=Player(skill=100)
        reference=[]
        for candidate in combinations(ids,2):
            recipe=brew(candidate,view=self.view,player=player)
            reference.append((candidate,acquisition_profit(context,candidate,total_base_gold_value(recipe)).value_per_effort))
        reference.sort(key=lambda item:(-item[1],item[0]))
        with patch('sqlite3.connect',side_effect=AssertionError('Catalog reopened')):
            result=search_recipes(view=self.view,ingredients=ids,player=player,objective=objective,top_k=3)
        self.assertTrue(result.complete)
        self.assertEqual(result.scope.candidate_count,3)
        self.assertEqual([(r.ingredient_ids,r.score) for r in result.recipes],reference)

    def test_result_predicates_utility_and_cancellation_compose(self):
        profile=EffectUtilityProfile({'REFA':3})
        wanted=recipe_predicate(AllOf((Effect('REFA'),Not(Effect('DGHE')))))
        snapshots=[]
        def objective(recipe):
            self.assertTrue(wanted(recipe))
            return score_utility(recipe,profile).net
        with patch('sqlite3.connect',side_effect=AssertionError('Catalog reopened')):
            complete=search_recipes(view=self.view,player=Player(),max_ingredients=3,
                constraints=(wanted,),objective=objective,top_k=10)
            partial=search_recipes(view=self.view,player=Player(),max_ingredients=3,
                constraints=(wanted,),objective=objective,top_k=10,
                on_progress=snapshots.append,
                should_cancel=lambda:bool(snapshots and snapshots[-1].evaluated_count>=2))
        self.assertEqual(complete.eligible_count,4)
        self.assertEqual([r.score for r in complete.recipes],[3]*4)
        self.assertTrue(partial.cancelled)
        self.assertFalse(partial.complete)
        self.assertEqual((partial.evaluated_count,partial.eligible_count),(2,2))
        self.assertTrue(snapshots[-1].cancelled)
        self.assertFalse(snapshots[-1].complete)
        self.assertTrue(all(r.score==3 for r in partial.recipes))
        # A three-contributor clique is still one realized effect, not 3 scores.
        triple=next(r for r in complete.recipes if len(r.ingredient_ids)==3)
        self.assertEqual(len(score_utility(triple.recipe,profile).contributions),1)

    def test_full_result_analysis_helpers_reject_projected_matching(self):
        masked=self.access.view(Lens('opaque_unknown',self.access.profile([]),b'pipeline-utility-key'))
        projected=brew(['Apple','Flour'],view=masked)
        with self.assertRaises(UnsupportedViewOperation):
            recipe_predicate(Not(Effect('DGHE')))(projected)
        with self.assertRaises(UnsupportedViewOperation):
            score_utility(projected,EffectUtilityProfile({}),missing_weight=0)

    def test_masked_query_then_safe_recipe_ranking_never_falls_back(self):
        profile=self.access.profile([])
        masked=self.access.view(Lens('opaque_unknown',profile,b'pipeline-test-key')).subset(
            lambda i:i.editor_id in {'Apple','Flour','Breadloaf'})
        self.assertFalse(search_ingredients(masked,Effect('REFA')).matches)
        # This is visible absence, NOT proof that the actual effect is absent.
        self.assertEqual(len(search_ingredients(masked,Not(Effect('REFA'))).matches),3)
        with patch('sqlite3.connect',side_effect=AssertionError('Catalog reopened')):
            result=search_recipes(view=masked,objective=lambda r:len(r['unknown_effects']),top_k=3)
            with self.assertRaises(UnsupportedViewOperation):
                search_recipes(view=masked,player=Player())
        self.assertTrue(result.recipes)
        self.assertTrue(all(r.recipe['mode']=='projected_matching' for r in result.recipes))
        self.assertTrue(all('base_gold_value' not in r.recipe for r in result.recipes))
        self.assertTrue(all(not r.recipe['known_effects'] for r in result.recipes))

if __name__=='__main__':unittest.main()
