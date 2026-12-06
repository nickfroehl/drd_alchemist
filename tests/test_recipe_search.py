"""Exhaustive tiny-scope and boundary regressions for recipe_search."""
from dataclasses import FrozenInstanceError, asdict
from itertools import combinations
import json
import math
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from alchemy_core.brew import DuplicateIngredientError, Player, brew
from alchemy_core.catalog_access import CatalogAccess, Lens, UnsupportedViewOperation
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from alchemy_core.recipe_search import (RankedRecipe, SearchProgress, SearchResult, base_gold_value,
                           candidate_space, evaluate_candidate, rank_recipes, search_recipes)


def tiny_access(effect_lists=(('REFA',), ('REFA',), ('DGHE',), ('DGHE',), ('REHE',))):
    ingredients = []
    for index, effects in enumerate(effect_lists, 1):
        ingredients.append(CatalogIngredient(
            f'{index:08X}', f'I{index}', f'Ingredient {index}',
            tuple(CatalogEffect(slot, code, f'Name {code}', code, code == 'DGHE')
                  for slot, code in enumerate(effects, 1))))
    return CatalogAccess(Catalog('tiny-recipe-search', tuple(ingredients)))


def effect_count(recipe):
    return len(recipe['effects'])


class CandidateSpaceTests(unittest.TestCase):
    def setUp(self):
        self.view = tiny_access().view()

    def test_pair_default_unique_canonical_deterministic(self):
        space = candidate_space(self.view)
        ids = tuple(i.ingredient_id for i in self.view.ingredients())
        self.assertEqual(list(space), list(combinations(ids, 2)))
        self.assertEqual(space.candidate_count, math.comb(5, 2))
        self.assertEqual(space.min_ingredients, 2)
        self.assertEqual(space.max_ingredients, 2)
        self.assertEqual(len(set(space)), space.candidate_count)
        reverse = candidate_space(self.view, ingredients=['I5', 'I4', 'I3', 'I2', 'I1'])
        self.assertEqual(list(reverse), list(space))

    def test_required_subset_exhaustive_reference(self):
        space = candidate_space(self.view, ingredients=['I4', 'I2', 'I3', 'I1'],
                                required=['Ingredient 2'], min_ingredients=2,
                                max_ingredients=4)
        expected = [combo for size in range(2, 5)
                    for combo in combinations(space.ingredient_ids, size)
                    if '00000002' in combo]
        self.assertEqual(list(space), expected)
        self.assertEqual(space.candidate_count, 7)
        exact = candidate_space(self.view, required=['I2', 'I1'])
        self.assertEqual(list(exact), [('00000001', '00000002')])

    def test_duplicates_outside_subset_and_invalid_sizes(self):
        for kwargs in (dict(ingredients=['I1', '00000001']),
                       dict(required=['I1', 'Ingredient 1']),
                       dict(ingredients=['I1', 'I2'], required=['I3']),
                       dict(required=['I1', 'I2', 'I3']),
                       dict(ingredients=['not visible']),
                       dict(min_ingredients=0), dict(max_ingredients=5),
                       dict(min_ingredients=3, max_ingredients=2),
                       dict(min_ingredients=True), dict(candidate_budget=-1)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                candidate_space(self.view, **kwargs)

    def test_budget_is_preflight_not_success_count_or_top_k(self):
        objective = Mock(return_value=1)
        with patch('alchemy_core.recipe_search.brew', side_effect=AssertionError('must not brew')):
            with self.assertRaisesRegex(ValueError, '10 candidates; budget is 9'):
                search_recipes(view=self.view, objective=objective, candidate_budget=9, top_k=1)
        objective.assert_not_called()
        self.assertEqual(candidate_space(self.view, candidate_budget=10).candidate_count, 10)
        empty = search_recipes(view=self.view, ingredients=[], objective=objective,
                               candidate_budget=0)
        self.assertTrue(empty.complete)
        self.assertEqual(empty.scope.candidate_count, 0)
        self.assertEqual(empty.evaluated_count, 0)
        self.assertEqual(empty.recipes, ())


class RecipeSearchTests(unittest.TestCase):
    def setUp(self):
        self.view = tiny_access().view()

    def test_tiny_exhaustive_reference_all_sizes_and_top_k(self):
        ids = tuple(i.ingredient_id for i in self.view.ingredients())
        player = Player(skill=100)
        reference = []
        for size in range(1, 5):
            for combo in combinations(ids, size):
                result = brew(combo, view=self.view, player=player)
                if result['success']:
                    result['selected_ingredient_ids'] = combo
                    reference.append((result['base_gold_value'] * result['yield_per_set'], combo, result))
        for maximize in (True, False):
            expected = sorted(reference, key=lambda r: (-r[0] if maximize else r[0], r[1]))
            for top_k in (1, 4, 100):
                with self.subTest(maximize=maximize, top_k=top_k):
                    found = search_recipes(view=self.view, player=player, min_ingredients=1,
                                           max_ingredients=4, maximize=maximize, top_k=top_k)
                    self.assertEqual([(r.score, r.ingredient_ids, r.recipe) for r in found.recipes],
                                     expected[:top_k])
                    self.assertTrue(found.complete)
                    self.assertEqual(found.evaluated_count, sum(math.comb(5, k) for k in range(1, 5)))
                    self.assertEqual(found.scope.candidate_count, found.evaluated_count)
                    self.assertEqual(found.eligible_count, len(expected))
                    self.assertEqual(found.player['skill'], 100)
                    self.assertEqual(found.scope.catalog_id, self.view.catalog_id)
                    self.assertEqual(found.objective_name, 'total_base_gold_value')

    def test_standalone_evaluation_uses_the_same_callback_and_identity_contract(self):
        item = evaluate_candidate(['I2', 'Ingredient 1'], view=self.view,
                                  objective=lambda r: len(r['selected_ingredient_ids']))
        self.assertEqual(item.score, 2)
        self.assertEqual(item.ingredient_ids, ('00000001', '00000002'))
        self.assertEqual(item.recipe['selected_ingredient_ids'], item.ingredient_ids)
        self.assertIsNone(evaluate_candidate(['I1', 'I3'], view=self.view,
                                             objective=effect_count))

    def test_disconnected_four_ingredient_matched_pairs(self):
        result = search_recipes(view=self.view, ingredients=['I4', 'I3', 'I2', 'I1'],
                                min_ingredients=4, max_ingredients=4,
                                objective=effect_count)
        self.assertEqual(result.scope.candidate_count, 1)
        self.assertEqual(result.recipes[0].score, 2)
        self.assertEqual({e['effect_id'] for e in result.recipes[0].recipe['effects']},
                         {'REFA', 'DGHE'})

    def test_required_stock_does_not_need_to_supply_an_effect(self):
        result = search_recipes(view=self.view, required=['I5'], min_ingredients=3,
                                max_ingredients=3, objective=effect_count)
        self.assertEqual(result.scope.candidate_count, math.comb(4, 2))
        self.assertEqual(result.evaluated_count, 6)
        self.assertEqual(result.eligible_count, 2)
        self.assertTrue(all('00000005' in r.ingredient_ids for r in result.recipes))

    def test_mixed_poison_and_expert_outcomes_are_not_filtered(self):
        view = tiny_access((('REFA', 'DGHE'), ('REFA', 'DGHE'), ('DGHE',))).view()
        basic = search_recipes(view=view, objective=effect_count)
        self.assertEqual(basic.eligible_count, 3)
        mixed = next(r.recipe for r in basic.recipes if len(r.recipe['effects']) == 2)
        self.assertEqual(mixed['kind'], 'potion')
        self.assertEqual({e['hostile'] for e in mixed['effects']}, {False, True})
        advanced = search_recipes(view=view, player=Player(skill=75))
        self.assertEqual(advanced.eligible_count, 3)
        self.assertIn('poison', [r.recipe['kind'] for r in advanced.recipes])
        potion = next(r.recipe for r in advanced.recipes if r.recipe['kind'] == 'potion')
        self.assertEqual(len(potion['removed_effects']), 1)
        self.assertFalse(any(e['hostile'] for e in potion['effects']))

    def test_custom_objective_constraints_none_and_ties(self):
        class CustomObjective:
            def __call__(self, recipe):
                return -len(recipe['ingredients'])

        constraint = lambda r: r['kind'] == 'poison'
        result = search_recipes(view=self.view, objective=CustomObjective(),
                                constraints=[constraint], maximize=False, max_ingredients=3)
        self.assertEqual(result.constraint_count, 1)
        self.assertEqual(result.recipes[0].score, -3)
        self.assertTrue(all(r.recipe['kind'] == 'poison' for r in result.recipes))
        self.assertEqual(result.objective_name, 'CustomObjective')
        none = search_recipes(view=self.view, objective=lambda r: None)
        self.assertEqual(none.eligible_count, 0)
        self.assertEqual(none.evaluated_count, 10)
        ties = search_recipes(view=self.view, objective=lambda r: 1, max_ingredients=3)
        self.assertEqual([r.ingredient_ids for r in ties.recipes],
                         sorted(r.ingredient_ids for r in ties.recipes))

    def test_failed_brews_skip_callbacks_and_exceptions_propagate(self):
        objective, constraint = Mock(), Mock()
        result = search_recipes(view=self.view, ingredients=['I1', 'I3'],
                                objective=objective, constraints=[constraint])
        self.assertEqual(result.eligible_count, 0)
        objective.assert_not_called()
        constraint.assert_not_called()
        with self.assertRaisesRegex(RuntimeError, 'objective bug'):
            search_recipes(view=self.view, objective=Mock(side_effect=RuntimeError('objective bug')))
        with self.assertRaisesRegex(KeyError, 'predicate bug'):
            search_recipes(view=self.view, objective=effect_count,
                           constraints=[Mock(side_effect=KeyError('predicate bug'))])
        with self.assertRaisesRegex(ValueError, 'Requested removal'):
            search_recipes(view=self.view, player=Player(remove=('not matched',)))
        with self.assertRaises(ValueError):
            search_recipes(view=self.view, player=Player(mortar=0))
        with patch('alchemy_core.recipe_search.brew', side_effect=ValueError('unexpected brew failure')):
            with self.assertRaisesRegex(ValueError, 'unexpected brew failure'):
                search_recipes(view=self.view, objective=effect_count)
        # Even the special brew error must propagate when raised by a callback.
        with self.assertRaises(DuplicateIngredientError):
            search_recipes(view=self.view,
                           objective=Mock(side_effect=DuplicateIngredientError('callback bug')))

    def test_invalid_scores_and_ranking_direction(self):
        for score in (math.nan, math.inf, -math.inf):
            with self.subTest(score=score), self.assertRaisesRegex(ValueError, 'finite'):
                search_recipes(view=self.view, objective=lambda r: score)
            with self.assertRaisesRegex(ValueError, 'finite'):
                rank_recipes([RankedRecipe(('a',), score, {})])
        ranked = [RankedRecipe(('b',), 2, {}), RankedRecipe(('a',), 2, {}),
                  RankedRecipe(('c',), 1, {})]
        self.assertEqual([r.ingredient_ids for r in rank_recipes(ranked, top_k=2)], [('a',), ('b',)])
        self.assertEqual(rank_recipes(ranked, maximize=False, top_k=1)[0].score, 1)
        with self.assertRaises(ValueError):
            search_recipes(view=self.view, objective=effect_count, top_k=0)
        with self.assertRaises(TypeError):
            search_recipes(view=self.view, objective=effect_count, maximize='yes')

    def test_formula_data_loaded_once_only_after_preflight_for_advanced_search(self):
        read_text = Path.read_text
        with patch.object(Path, 'read_text', autospec=True, side_effect=read_text) as reader:
            search_recipes(view=self.view, player=Player())
            reader.assert_called_once()
            self.assertEqual(reader.call_args.args[0].name, 'brewing.json')
        for kwargs in (dict(objective=effect_count),
                       dict(player=Player(), ingredients=[])):
            with patch.object(Path, 'read_text', side_effect=AssertionError('no formulas needed')):
                search_recipes(view=self.view, **kwargs)
        with patch.object(Path, 'read_text', side_effect=AssertionError('preflight first')):
            with self.assertRaisesRegex(ValueError, 'budget'):
                search_recipes(view=self.view, player=Player(), candidate_budget=1)

    def test_arity_validated_before_any_brew_even_empty_subset(self):
        for kwargs in (dict(player=None, min_ingredients=1),
                       dict(player=Player(skill=99), min_ingredients=1),
                       dict(player=Player(skill=24), max_ingredients=3),
                       dict(player=Player(skill=49), max_ingredients=4),
                       dict(player=Player(skill=math.nan)),
                       dict(player=Player(skill=101))):
            with self.subTest(kwargs=kwargs), patch('alchemy_core.recipe_search.brew') as brewing:
                with self.assertRaises(ValueError):
                    search_recipes(view=self.view, ingredients=[], objective=effect_count, **kwargs)
                brewing.assert_not_called()
        master = search_recipes(view=self.view, player=Player(skill=100),
                                min_ingredients=1, max_ingredients=1)
        self.assertEqual(master.eligible_count, 5)
        self.assertTrue(all(r.recipe['yield_per_set'] == 2 for r in master.recipes))
        for kwargs in ({}, {'player': None}):
            with self.assertRaisesRegex(ValueError, 'explicit safe objective'):
                search_recipes(view=self.view, **kwargs)
        with self.assertRaises(TypeError):
            search_recipes(view=None, objective=effect_count)

    def test_repeated_effect_slots_do_not_supply_two_types(self):
        view = tiny_access((('REFA', 'REFA'), ('DGHE',), ('REFA',))).view()
        result = search_recipes(view=view, objective=effect_count)
        self.assertEqual(result.eligible_count, 1)
        self.assertEqual(result.recipes[0].ingredient_ids, ('00000001', '00000003'))
        with self.assertRaises(ValueError):
            evaluate_candidate(['I1', '00000001'], view=view, objective=effect_count)


class SearchProgressTests(unittest.TestCase):
    def setUp(self):
        self.view = tiny_access().view()

    def assert_terminal_matches(self, snapshots, result):
        self.assertEqual(snapshots[-1], SearchProgress(
            result.scope.candidate_count, result.evaluated_count, result.invalid_count,
            result.eligible_count, result.complete, result.cancelled))
        self.assertEqual(sum(s.complete or s.cancelled for s in snapshots), 1)
        self.assertEqual(len(snapshots), len(set(snapshots)))
        for previous, current in zip(snapshots, snapshots[1:]):
            self.assertEqual(previous.total_count, current.total_count)
            for field in ('evaluated_count', 'invalid_count', 'eligible_count'):
                self.assertLessEqual(getattr(previous, field), getattr(current, field))
        for snapshot in snapshots:
            self.assertLessEqual(snapshot.invalid_count + snapshot.eligible_count,
                                 snapshot.evaluated_count)
            self.assertLessEqual(snapshot.evaluated_count, snapshot.total_count)
            self.assertFalse(snapshot.complete and snapshot.cancelled)

    def test_complete_snapshots_include_every_failed_attempt_and_are_immutable(self):
        snapshots = []
        cancel = Mock(return_value=False)
        result = search_recipes(view=self.view, objective=effect_count,
                                should_cancel=cancel, on_progress=snapshots.append)
        self.assertEqual(snapshots[0], SearchProgress(10, 0, 0, 0, False, False))
        self.assertEqual([s.evaluated_count for s in snapshots], list(range(11)))
        self.assertEqual([s.eligible_count for s in snapshots], [0, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2])
        self.assertEqual(cancel.call_count, 10)
        self.assert_terminal_matches(snapshots, result)
        with self.assertRaises(FrozenInstanceError):
            snapshots[0].evaluated_count = 10

    def test_cancel_before_formulas_brew_or_recipe_callbacks(self):
        objective, constraint = Mock(), Mock()
        snapshots = []
        with patch.object(Path, 'read_text', side_effect=AssertionError('no formulas')), \
             patch('alchemy_core.recipe_search.brew', side_effect=AssertionError('no brew')), \
             patch('sqlite3.connect', side_effect=AssertionError('no SQL')):
            result = search_recipes(view=self.view, player=Player(), objective=objective,
                                    constraints=[constraint], should_cancel=lambda: True,
                                    on_progress=snapshots.append)
        self.assertFalse(result.complete)
        self.assertTrue(result.cancelled)
        self.assertEqual(result.evaluated_count, 0)
        self.assertEqual(result.recipes, ())
        self.assertEqual(len(snapshots), 2)
        self.assert_terminal_matches(snapshots, result)
        objective.assert_not_called()
        constraint.assert_not_called()

    def test_initial_progress_can_cancel_before_first_formula_load(self):
        snapshots = []
        with patch.object(Path, 'read_text', side_effect=AssertionError('no formulas')):
            result = search_recipes(view=self.view, player=Player(),
                                    should_cancel=lambda: bool(snapshots),
                                    on_progress=snapshots.append)
        self.assertTrue(result.cancelled)
        self.assertEqual(result.evaluated_count, 0)
        self.assert_terminal_matches(snapshots, result)

    def test_cancel_during_failed_candidates_and_all_ineligible(self):
        # Unique effects: every brew fails. Shared effects: predicates/objective
        # may reject every otherwise successful recipe. Each must still progress.
        for effects, constraints, objective in (
                ((('REFA',), ('DGHE',), ('REHE',)), (), Mock()),
                ((('REFA',),) * 3, (lambda r: False,), Mock()),
                ((('REFA',),) * 3, (), lambda r: None)):
            with self.subTest(effects=effects, constraints=constraints):
                snapshots = []
                result = search_recipes(
                    view=tiny_access(effects).view(), objective=objective,
                    constraints=constraints, on_progress=snapshots.append,
                    should_cancel=lambda: snapshots[-1].evaluated_count == 2)
                self.assertEqual(result.evaluated_count, 2)
                self.assertEqual(result.eligible_count, 0)
                self.assertEqual(result.invalid_count, 0)
                self.assertEqual(result.recipes, ())
                self.assertFalse(result.complete)
                self.assertTrue(result.cancelled)
                self.assert_terminal_matches(snapshots, result)
                if isinstance(objective, Mock):
                    objective.assert_not_called()

    def test_cancelled_top_k_is_deterministic_prefix_for_both_directions(self):
        objective = lambda r: sum(int(i, 16) for i in r['selected_ingredient_ids'])
        prefix = list(candidate_space(self.view))[:8]
        reference = [item for ids in prefix
                     if (item := evaluate_candidate(ids, view=self.view, objective=objective))]
        for maximize in (True, False):
            snapshots = []
            with patch('sqlite3.connect', side_effect=AssertionError('no SQL')):
                result = search_recipes(
                    view=self.view, objective=objective, top_k=1, maximize=maximize,
                    on_progress=snapshots.append,
                    should_cancel=lambda: snapshots[-1].evaluated_count == 8)
            self.assertEqual(result.recipes, rank_recipes(reference, top_k=1, maximize=maximize))
            self.assertEqual(result.eligible_count, 2)
            self.assertEqual(len(result.recipes), 1)
            self.assertFalse(result.complete)
            self.assertTrue(result.cancelled)
            self.assert_terminal_matches(snapshots, result)

    def test_duplicate_attempts_progress_and_can_cancel(self):
        snapshots = []
        objective, constraint = Mock(), Mock()
        with patch('alchemy_core.recipe_search.brew', side_effect=DuplicateIngredientError('converted')) as brewing:
            result = search_recipes(
                view=self.view, objective=objective, constraints=[constraint],
                on_progress=snapshots.append,
                should_cancel=lambda: snapshots[-1].invalid_count == 2)
        self.assertEqual(brewing.call_count, 2)
        self.assertEqual(result.invalid_count, 2)
        self.assertEqual(result.evaluated_count, 2)
        self.assertTrue(result.cancelled)
        self.assertEqual([s.invalid_count for s in snapshots], [0, 1, 2, 2])
        self.assert_terminal_matches(snapshots, result)
        objective.assert_not_called()
        constraint.assert_not_called()

    def test_last_boundary_exhaustion_wins_even_when_final_callback_requests_cancel(self):
        snapshots = []
        cancel = Mock(side_effect=lambda: snapshots[-1].evaluated_count == 1)
        result = search_recipes(view=self.view, ingredients=['I1', 'I2'],
                                objective=effect_count, should_cancel=cancel,
                                on_progress=snapshots.append)
        self.assertTrue(result.complete)
        self.assertFalse(result.cancelled)
        cancel.assert_called_once_with()
        self.assertEqual([s.evaluated_count for s in snapshots], [0, 1])
        self.assert_terminal_matches(snapshots, result)

    def test_empty_scope_has_one_complete_snapshot_and_never_polls_cancel(self):
        snapshots = []
        cancel = Mock(side_effect=AssertionError('already exhausted'))
        with patch.object(Path, 'read_text', side_effect=AssertionError('no formulas')):
            result = search_recipes(view=self.view, ingredients=[], player=Player(),
                                    should_cancel=cancel, on_progress=snapshots.append)
        self.assertEqual(snapshots, [SearchProgress(0, 0, 0, 0, True, False)])
        self.assert_terminal_matches(snapshots, result)
        cancel.assert_not_called()

    def test_budget_and_invalid_inputs_run_no_hooks(self):
        for kwargs in (dict(candidate_budget=9), dict(top_k=0),
                       dict(ingredients=['I1', 'I1']), dict(constraints=[False]),
                       dict(player=Player(skill=101))):
            progress, cancel = Mock(), Mock()
            with self.subTest(kwargs=kwargs), patch('alchemy_core.recipe_search.brew') as brewing, \
                 patch.object(Path, 'read_text', side_effect=AssertionError('preflight first')):
                with self.assertRaises((ValueError, TypeError)):
                    search_recipes(view=self.view, objective=effect_count,
                                   on_progress=progress, should_cancel=cancel, **kwargs)
                progress.assert_not_called()
                cancel.assert_not_called()
                brewing.assert_not_called()
        for kwargs in (dict(on_progress=False), dict(should_cancel=42)):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(TypeError, 'must be callable'):
                search_recipes(view=self.view, objective=effect_count, **kwargs)

    def test_hook_errors_propagate_without_synthetic_terminal_notification(self):
        for error in (RuntimeError('hook bug'), DuplicateIngredientError('hook bug')):
            for boundary in (0, 1):
                snapshots = []

                def progress(snapshot):
                    snapshots.append(snapshot)
                    if snapshot.evaluated_count == boundary:
                        raise error

                with self.subTest(error=error, boundary=boundary), \
                     self.assertRaises(type(error)) as caught:
                    search_recipes(view=self.view, objective=effect_count, on_progress=progress)
                self.assertIs(caught.exception, error)
                self.assertEqual(len(snapshots), boundary + 1)
                self.assertFalse(any(s.complete or s.cancelled for s in snapshots))
            snapshots = []
            with self.assertRaises(type(error)) as caught:
                search_recipes(view=self.view, objective=effect_count, on_progress=snapshots.append,
                               should_cancel=Mock(side_effect=error))
            self.assertIs(caught.exception, error)
            self.assertEqual(len(snapshots), 1)

    def test_recipe_callbacks_can_request_cancellation_without_being_interrupted(self):
        for requesting_callback in ('constraint', 'objective'):
            snapshots, events = [], []
            cancelled = False

            def constraint(recipe):
                nonlocal cancelled
                events.append('constraint')
                cancelled = requesting_callback == 'constraint'
                return True

            def objective(recipe):
                nonlocal cancelled
                events.append('objective')
                cancelled = True
                return 1

            result = search_recipes(view=self.view, constraints=[constraint], objective=objective,
                                    should_cancel=lambda: cancelled, on_progress=snapshots.append)
            self.assertEqual(events, ['constraint', 'objective'])
            self.assertEqual(result.evaluated_count, 1)
            self.assertEqual(result.eligible_count, 1)
            self.assertTrue(result.cancelled)
            self.assert_terminal_matches(snapshots, result)

    def test_no_hook_equivalence_full_and_masked_and_formula_load_once(self):
        access = tiny_access()
        for view, kwargs in (
                (access.view(), dict(player=Player())),
                (access.view(), dict(objective=effect_count)),
                (access.view(Lens('opaque_unknown', access.profile(), b'progress-test-key')),
                 dict(objective=lambda r: len(r['known_effects']) + r['unknown_effect_count']))):
            baseline = search_recipes(view=view, **kwargs)
            snapshots = []
            read_text = Path.read_text
            with patch('sqlite3.connect', side_effect=AssertionError('no SQL')), \
                 patch.object(Path, 'read_text', autospec=True, side_effect=read_text) as reader:
                result = search_recipes(view=view, **kwargs, should_cancel=lambda: False,
                                        on_progress=snapshots.append)
            self.assertEqual(result, baseline)
            self.assertEqual(reader.call_count, 1 if 'player' in kwargs else 0)
            self.assert_terminal_matches(snapshots, result)
            # New fields remain additive for existing positional consumers.
            legacy_args = [getattr(result, field) for field in SearchResult.__dataclass_fields__
                           if field != 'cancelled']
            self.assertEqual(SearchResult(*legacy_args), result)

    def test_masked_cancellation_stays_projected_with_counter_only_snapshots(self):
        access = tiny_access()
        view = access.view(Lens('opaque_unknown', access.profile(), b'progress-test-key'))
        snapshots = []
        with patch('sqlite3.connect', side_effect=AssertionError('no SQL')), \
             patch.object(Path, 'read_text', side_effect=AssertionError('no masked formulas')):
            result = search_recipes(
                view=view, objective=lambda r: r['unknown_effect_count'],
                should_cancel=lambda: snapshots[-1].evaluated_count == 2,
                on_progress=snapshots.append)
        self.assertTrue(result.cancelled)
        self.assertEqual(result.evaluated_count, 2)
        self.assert_terminal_matches(snapshots, result)
        serialized = json.dumps((asdict(result), [asdict(s) for s in snapshots]))
        for hidden in ('REFA', 'DGHE', 'Name REFA', 'base_gold_value'):
            self.assertNotIn(hidden, serialized)


class MaskedRecipeSearchTests(unittest.TestCase):
    def test_opaque_matching_no_numeric_or_hidden_identity_fallback(self):
        access = tiny_access()
        view = access.view(Lens('opaque_unknown', access.profile(), b'recipe-tests-private-key'))
        objective = lambda r: len(r['known_effects']) + r['unknown_effect_count']
        with patch('sqlite3.connect', side_effect=AssertionError('no SQL')), \
             patch.object(Path, 'read_text', side_effect=AssertionError('no masked formulas')):
            result = search_recipes(view=view, objective=objective)
        self.assertEqual(result.eligible_count, 2)
        self.assertEqual(result.scope.scheme, 'opaque_unknown')
        serialized = json.dumps(asdict(result))
        for hidden in ('REFA', 'DGHE', 'Name REFA', 'base_gold_value', 'value_contribution'):
            self.assertNotIn(hidden, serialized)
        self.assertTrue(all(r.recipe['mode'] == 'projected_matching' for r in result.recipes))
        with self.assertRaisesRegex(ValueError, 'explicit safe objective'):
            search_recipes(view=view)
        # A caller asking for unavailable numeric facts gets an error, not a fallback.
        with self.assertRaises(KeyError):
            search_recipes(view=view, objective=lambda r: r['base_gold_value'])
        for ingredients in (None, []):
            with self.assertRaises(UnsupportedViewOperation):
                search_recipes(view=view, ingredients=ingredients, player=Player(),
                               objective=objective)

    def test_hide_unknown_and_explicit_subset_remain_authoritative(self):
        access = tiny_access()
        profile = access.profile([('00000001', 1), ('00000002', 1)])
        view = access.view(Lens('hide_unknown', profile))
        objective = lambda r: len(r['known_effects'])
        result = search_recipes(view=view, objective=objective)
        self.assertEqual(result.scope.ingredient_ids, ('00000001', '00000002'))
        self.assertEqual(result.scope.candidate_count, 1)
        self.assertEqual(result.recipes[0].score, 1)
        with self.assertRaises(ValueError):
            search_recipes(view=view, ingredients=['I1', 'I3'], objective=objective)
        subset = access.view().subset(lambda i: i.editor_id in ('I1', 'I2'))
        with patch.object(CatalogAccess, 'from_sqlite', side_effect=AssertionError('no fallback')):
            result = search_recipes(view=subset, objective=effect_count)
        self.assertEqual(result.scope.candidate_count, 1)
        self.assertEqual(result.eligible_count, 1)


class ActualCatalogRecipeSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Derived SQLite is sufficient: no ignored Oblivion.esm/extraction required.
        cls.view = CatalogAccess.from_sqlite().view()

    def test_actual_base_gold_value_player_snapshot_and_no_sql(self):
        player = Player(known={('0003365D', 1)})
        with patch('sqlite3.connect', side_effect=AssertionError('no SQL after view built')):
            result = search_recipes(view=self.view, ingredients=['Apple', 'Flour'], player=player)
            reference = brew(['Apple', 'Flour'], view=self.view, player=player)
        reference['selected_ingredient_ids'] = result.recipes[0].ingredient_ids
        self.assertEqual(result.recipes[0].recipe, reference)
        self.assertEqual(result.recipes[0].score, 13)
        self.assertEqual(result.recipes[0].score, reference['base_gold_value'])
        self.assertIsNone(result.recipes[0].recipe['merchant_sale_value'])
        self.assertEqual(result.player['known'], [('0003365D', 1)])
        player.known.clear()
        self.assertEqual(result.player['known'], [('0003365D', 1)])
        json.dumps(asdict(result))

    def test_master_default_values_total_crafted_output_not_sale_proceeds(self):
        player = Player(skill=100)
        result = search_recipes(view=self.view, ingredients=['Apple'], player=player,
                                min_ingredients=1, max_ingredients=1)
        recipe = result.recipes[0].recipe
        self.assertEqual(recipe['yield_per_set'], 2)
        self.assertEqual(result.recipes[0].score, 2 * recipe['base_gold_value'])
        per_item = search_recipes(view=self.view, ingredients=['Apple'], player=player,
                                  min_ingredients=1, max_ingredients=1,
                                  objective=base_gold_value)
        self.assertEqual(per_item.recipes[0].score, recipe['base_gold_value'])
        # A GUI can close over arbitrary context and use canonical brewed IDs.
        costs = {self.view.resolve('Apple').ingredient_id: 3}
        objective = lambda r: (r['base_gold_value'] * r['yield_per_set']
                               - sum(costs[i['form_id']] for i in r['ingredients']))
        custom = search_recipes(view=self.view, ingredients=['Apple'], player=player,
                                min_ingredients=1, max_ingredients=1, objective=objective)
        self.assertEqual(custom.recipes[0].score, result.recipes[0].score - 3)

    def test_default_pairs_and_four_size_budget_guard(self):
        count = len(self.view.ingredients())
        self.assertEqual(candidate_space(self.view).candidate_count, math.comb(count, 2))
        with patch('alchemy_core.recipe_search.brew', side_effect=AssertionError('must preflight')):
            with self.assertRaisesRegex(ValueError, 'budget'):
                search_recipes(view=self.view, player=Player(), max_ingredients=4)

    def test_menu_converted_duplicate_candidates_are_counted_not_scored(self):
        objective = Mock(return_value=1)
        result = search_recipes(view=self.view, ingredients=['MG01Bonemeal', 'Bonemeal'],
                                player=Player(), objective=objective)
        self.assertTrue(result.complete)
        self.assertEqual(result.scope.candidate_count, 1)
        self.assertEqual(result.evaluated_count, 1)
        self.assertEqual(result.invalid_count, 1)
        self.assertEqual(result.eligible_count, 0)
        objective.assert_not_called()
        with self.assertRaises(DuplicateIngredientError):
            brew(['MG01Bonemeal', 'Bonemeal'], view=self.view, player=Player())
        # Explicit aliases for the same original identity are still input errors.
        with self.assertRaisesRegex(ValueError, 'Duplicate ingredient types'):
            search_recipes(view=self.view, ingredients=['Bonemeal', 'Bonemeal'], player=Player())

    def test_menu_conversion_preserves_original_ids_for_acquisition_objectives(self):
        original = self.view.resolve('MG01Bonemeal').ingredient_id
        converted = self.view.resolve('Bonemeal').ingredient_id
        objective = lambda r: 7 if r['selected_ingredient_ids'] == (original,) else 0
        result = search_recipes(view=self.view, ingredients=['MG01Bonemeal'],
                                min_ingredients=1, max_ingredients=1,
                                player=Player(skill=100), objective=objective)
        self.assertEqual(result.recipes[0].ingredient_ids, (original,))
        self.assertEqual(result.recipes[0].recipe['selected_ingredient_ids'], (original,))
        self.assertEqual(result.recipes[0].recipe['ingredients'][0]['form_id'], converted)
        self.assertEqual(result.recipes[0].score, 7)

    def test_entire_default_full_advanced_scope_completes(self):
        result = search_recipes(view=self.view, player=Player(), top_k=3)
        self.assertTrue(result.complete)
        self.assertEqual(result.evaluated_count, math.comb(len(self.view.ingredients()), 2))
        self.assertGreater(result.invalid_count, 0)
        self.assertEqual(len(result.recipes), 3)


if __name__ == '__main__':
    unittest.main()
