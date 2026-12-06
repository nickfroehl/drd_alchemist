"""Result-level semantics and search-constraint regressions for recipe_predicates."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
from itertools import combinations
from pathlib import Path
import unittest
from unittest.mock import patch

from alchemy_core.brew import Player, brew
from alchemy_core.catalog_access import CatalogAccess, Lens, UnsupportedViewOperation
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from alchemy_core.effect_queries import AllOf, AnyOf, Effect, Not, search_ingredients
from alchemy_core.recipe_predicates import recipe_matches, recipe_predicate
from alchemy_core.recipe_search import search_recipes


def fixture(effect_lists=(('REFA',), ('REFA',), ('DGHE',), ('DGHE',), ('REHE',))):
    return CatalogAccess(Catalog('recipe-predicate-fixture', tuple(
        CatalogIngredient(f'{index:08X}', f'I{index}', f'Ingredient {index}', tuple(
            CatalogEffect(slot, identity, f'Name {identity}', identity.split(':')[0],
                          identity.startswith('DG'))
            for slot, identity in enumerate(identities, 1)))
        for index, identities in enumerate(effect_lists, 1))))


def result(*identities, success=True, mode='basic_matching'):
    return dict(mode=mode, success=success,
                effects=[dict(effect_id=identity) for identity in identities])


def effect_count(recipe):
    return len(recipe['effects'])


def reference(expression, identities):
    """Independent truth-table oracle for successful full-result effects."""
    if type(expression) is Effect:
        return expression.identity in identities
    if type(expression) is Not:
        return not reference(expression.operand, identities)
    answers = [reference(operand, identities) for operand in expression.operands]
    return all(answers) if type(expression) is AllOf else any(answers)


class RecipePredicatesTests(unittest.TestCase):
    def test_result_and_is_not_per_ingredient_and_and_needs_two_contributors(self):
        # No individual ingredient contains all three effects, but each resulting
        # effect is contributed by two distinct ingredients in this triple.
        view = fixture((('REFA', 'DGHE'), ('DGHE', 'REHE'), ('REFA', 'REHE'))).view()
        wanted = AllOf(tuple(Effect(e) for e in ('REFA', 'DGHE', 'REHE')))
        self.assertEqual(search_ingredients(view, wanted).matches, ())
        for i in view.ingredients():
            self.assertFalse(recipe_matches(result(*(e.effect_id for e in i.effects)), wanted))
        recipe = brew(['I1', 'I2', 'I3'], view=view)
        self.assertTrue(recipe_matches(recipe, wanted))
        self.assertEqual({len(e['contributors']) for e in recipe['effects']}, {2})
        # Union of raw ingredient memberships would wrongly include unmatched REHE.
        pair = brew(['I1', 'I2'], view=view)
        self.assertTrue(recipe_matches(pair, AllOf((Effect('DGHE'), Not(Effect('REHE'))))))
        self.assertFalse(recipe_matches(pair, Effect('REFA')))

    def test_not_excludes_extra_result_effects_not_unmatched_ingredient_effects(self):
        view = fixture((('REFA', 'DGHE'), ('REFA',), ('DGHE',))).view()
        expression = AllOf((Effect('REFA'), Not(Effect('DGHE'))))
        self.assertTrue(recipe_matches(brew(['I1', 'I2'], view=view), expression))
        self.assertFalse(recipe_matches(brew(['I1', 'I2', 'I3'], view=view), expression))
        self.assertTrue(recipe_matches(result('REFA'), Not(Effect('Unavailable'))))
        self.assertFalse(recipe_matches(result('REFA'), Effect('Unavailable')))

    def test_empty_nested_duplicate_expressions_and_failed_brews(self):
        a, b = Effect('REFA'), Effect('DGHE')
        cases = ((AllOf(), True), (AnyOf(), False), (Not(AllOf()), False),
                 (Not(AnyOf()), True), (Not(b), True), (Not(Not(a)), True),
                 (AllOf((a, a)), True), (AnyOf((b, b)), False),
                 (AllOf((a, Not(a))), False), (AnyOf((a, Not(a))), True),
                 (Not(AnyOf((b, AllOf((a, b))))), True))
        for expression, expected in cases:
            with self.subTest(expression=expression):
                self.assertIs(recipe_matches(result('REFA'), expression), expected)
                self.assertIs(recipe_predicate(expression)(result('REFA')), expected)
                self.assertFalse(recipe_matches(result(success=False), expression))
        failed = brew(['I1', 'I3'], view=fixture().view())
        for expression in (AllOf(), Not(a), Not(AnyOf())):
            self.assertFalse(recipe_matches(failed, expression))
        # An explicit failed flag is authoritative, even if a caller retained IDs.
        self.assertFalse(recipe_matches(result('REFA', success=False), AllOf()))

    def test_exact_attribute_and_scripted_variant_ids_not_names_or_codes(self):
        script = 'SEFF:00012345:Scripted effect (variant)'
        recipe = result('FOAT:2', 'DGAT:7', script)
        for identity in ('FOAT:2', 'DGAT:7', script):
            self.assertTrue(recipe_matches(recipe, Effect(identity)))
        for identity in ('FOAT', 'FOAT:1', 'foat:2', 'DGAT', 'DGAT:2',
                         'FortifyIntelligence', 'SEFF',
                         'SEFF:00012346:Scripted effect (variant)',
                         'SEFF:00012345:Scripted effect (other)'):
            self.assertFalse(recipe_matches(recipe, Effect(identity)))
        view = fixture((('FOAT:2',), ('FOAT:2',), ('FOAT:1',))).view()
        self.assertTrue(recipe_matches(brew(['I1', 'I2'], view=view), Effect('FOAT:2')))
        self.assertFalse(recipe_matches(brew(['I1', 'I3'], view=view), Effect('FOAT:2')))

    def test_disconnected_matched_pairs_are_a_valid_recipe(self):
        view = fixture().view()
        expression = AllOf((Effect('REFA'), Effect('DGHE')))
        found = search_recipes(view=view, ingredients=['I1', 'I2', 'I3', 'I4'],
                               min_ingredients=4, max_ingredients=4, objective=effect_count,
                               constraints=(recipe_predicate(expression),))
        self.assertTrue(found.complete)
        self.assertEqual(found.eligible_count, 1)
        self.assertTrue(recipe_matches(found.recipes[0].recipe, expression))
        self.assertEqual({e['ingredient_count'] for e in found.recipes[0].recipe['effects']}, {2})

    def test_tiny_exhaustive_equivalence_with_search_constraints(self):
        view = fixture((('REFA', 'DGHE'), ('REFA',), ('DGHE',),
                        ('REHE',), ('REHE',))).view()
        ids = tuple(i.ingredient_id for i in view.ingredients())
        a, b, c = Effect('REFA'), Effect('DGHE'), Effect('REHE')
        expressions = (AllOf(), AnyOf(), a, Not(a), AllOf((a, b)),
                       AllOf((a, Not(b))), AnyOf((b, c)),
                       Not(AllOf((AnyOf((a, b)), Not(c)))), Effect('unknown'))
        for player in (None, Player(skill=50), Player(skill=75), Player(skill=100)):
            # Master also exercises full single-ingredient results.
            minimum = 1 if player and player.skill == 100 else 2
            candidates = [(combo, brew(combo, view=view, player=player))
                          for size in range(minimum, 5) for combo in combinations(ids, size)]
            for expression in expressions:
                with self.subTest(player=player, expression=expression):
                    expected = []
                    for combo, recipe in candidates:
                        identities = {e['effect_id'] for e in recipe['effects']}
                        matches = recipe['success'] and reference(expression, identities)
                        self.assertIs(recipe_matches(recipe, expression), matches)
                        if matches:
                            expected.append(combo)
                    found = search_recipes(
                        view=view, player=player, min_ingredients=minimum, max_ingredients=4,
                        objective=lambda r: 1, constraints=(recipe_predicate(expression),), top_k=100)
                    self.assertEqual([r.ingredient_ids for r in found.recipes], sorted(expected))
                    self.assertTrue(found.complete)
                    self.assertEqual(found.eligible_count, len(expected))
                    self.assertEqual(found.evaluated_count, len(candidates))
                    self.assertEqual(found.constraint_count, 1)

    def test_masked_results_fail_closed_for_positive_negative_and_empty_queries(self):
        access = fixture((('REFA',), ('REFA',)))
        profile = access.profile([('00000001', 1), ('00000002', 1)])
        for scheme in ('hide_unknown', 'opaque_unknown'):
            lens = Lens(scheme, profile, b'predicate-test-key' if scheme == 'opaque_unknown' else None)
            masked = brew(['I1', 'I2'], view=access.view(lens))
            self.assertEqual(masked['mode'], 'projected_matching')
            for expression in (Effect('REFA'), Not(Effect('DGHE')), AllOf(), AnyOf()):
                with self.subTest(scheme=scheme, expression=expression):
                    with self.assertRaises(UnsupportedViewOperation):
                        recipe_matches(masked, expression)
                    with self.assertRaises(UnsupportedViewOperation):
                        recipe_predicate(expression)(masked)
        # A successful masked search cannot silently interpret hidden absence.
        with self.assertRaises(UnsupportedViewOperation):
            search_recipes(view=access.view(lens), objective=lambda r: 1,
                           constraints=(recipe_predicate(Not(Effect('DGHE'))),))

    def test_opaque_atoms_are_rejected_before_short_circuit_or_failure(self):
        opaque = Effect('opaque:token')
        for expression in (opaque, Not(opaque), AllOf((AnyOf(), opaque)),
                           AnyOf((AllOf(), opaque))):
            with self.subTest(expression=expression):
                with self.assertRaises(UnsupportedViewOperation):
                    recipe_predicate(expression)
                for recipe in (result('REFA'), result(success=False)):
                    with self.assertRaises(UnsupportedViewOperation):
                        recipe_matches(recipe, expression)
        with self.assertRaises(UnsupportedViewOperation):
            recipe_matches(result('opaque:token'), AllOf())

    def test_invalid_ast_and_result_types_are_rejected(self):
        class CustomEffect(Effect):
            pass

        for expression in ('REFA', {}, True, None, lambda: True, CustomEffect('REFA')):
            with self.subTest(expression=expression):
                with self.assertRaises(TypeError):
                    recipe_matches(result('REFA'), expression)
                with self.assertRaises(TypeError):
                    recipe_predicate(expression)
        # Defensively validate nested nodes too, even if frozen constructors were bypassed.
        bad = object.__new__(Not)
        object.__setattr__(bad, 'operand', True)
        with self.assertRaises(TypeError):
            recipe_matches(result('REFA'), AnyOf((AllOf(), bad)))
        for recipe in (None, [], 'REFA', True):
            with self.assertRaises(TypeError):
                recipe_matches(recipe, AllOf())
        for recipe in ({}, result(mode='made_up'), result(mode='projected_matching')):
            with self.assertRaises(UnsupportedViewOperation):
                recipe_matches(recipe, AllOf())
        for field in ('success', 'effects'):
            recipe = result('REFA')
            del recipe[field]
            with self.assertRaises(ValueError):
                recipe_matches(recipe, AllOf())
        for recipe in (dict(result(), success=1), dict(result(), effects=None),
                       dict(result(), effects='REFA'), dict(result(), effects=[True]),
                       dict(result(), effects=[dict(effect_id=None)])):
            with self.assertRaises(TypeError):
                recipe_matches(recipe, AllOf())
        for effects in ([{}], [dict(effect_id='')], [dict(effect_id='A B')]):
            with self.assertRaises(ValueError):
                recipe_matches(dict(result(), effects=effects), AllOf())

    def test_no_io_no_rebrewing_no_mutation_and_only_result_effects_matter(self):
        recipe = brew(['I1', 'I2'], view=fixture().view())
        recipe['removed_effects'] = [dict(effect_id='DGHE')]
        recipe['effects'][0]['known'] = False
        before = deepcopy(recipe)
        operands = [Effect('REFA'), Not(Effect('DGHE'))]
        expression = AllOf(operands)
        predicate = recipe_predicate(expression)
        operands.clear()
        with self.assertRaises(FrozenInstanceError):
            expression.operands = ()
        with patch('sqlite3.connect', side_effect=AssertionError('SQL')), \
             patch('builtins.open', side_effect=AssertionError('file I/O')), \
             patch.object(Path, 'read_text', side_effect=AssertionError('file I/O')), \
             patch.object(CatalogAccess, 'from_sqlite', side_effect=AssertionError('catalog I/O')), \
             patch('alchemy_core.brew.brew', side_effect=AssertionError('rebrewing')):
            self.assertTrue(recipe_matches(recipe, expression))
            self.assertTrue(predicate(recipe))
            self.assertFalse(recipe_matches(recipe, Effect('DGHE')))
        self.assertEqual(recipe, before)
        self.assertEqual(len(expression.operands), 2)
        # It is a predicate over the current supplied result, not a cached brew.
        recipe['effects'].append(dict(effect_id='DGHE'))
        self.assertFalse(predicate(recipe))


class FullCatalogRecipePredicatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = CatalogAccess.from_sqlite().view()

    def test_actual_expert_cleanup_and_manual_removal_result_semantics(self):
        tokens = ['Apple', 'CheeseWheel']
        expression = AllOf((Effect('REFA'), Not(Effect('DGAT:7'))))
        basic = brew(tokens, view=self.view)
        novice = brew(tokens, view=self.view, player=Player(skill=50))
        expert = brew(tokens, view=self.view, player=Player(skill=75))
        manual = brew(tokens, view=self.view, player=Player(skill=50, remove=('DGAT:7',)))
        for recipe in (basic, novice):
            self.assertFalse(recipe_matches(recipe, expression))
            self.assertTrue(recipe_matches(recipe, Effect('DGAT:7')))
        for recipe in (expert, manual):
            self.assertTrue(recipe_matches(recipe, expression))
            self.assertFalse(recipe_matches(recipe, Effect('DGAT:7')))
            self.assertIn('DGAT:7', {e['effect_id'] for e in recipe['removed_effects']})
        self.assertEqual(manual['removed_effects'][0]['reason'], 'manual')
        removed_positive = brew(tokens, view=self.view,
                                player=Player(skill=50, remove=('FOAT:2',)))
        self.assertFalse(recipe_matches(removed_positive, Effect('FOAT:2')))
        self.assertTrue(recipe_matches(removed_positive, Effect('DGAT:7')))
        failed = brew(['Apple', 'Flour'], view=self.view, player=Player(remove=('REFA',)))
        self.assertFalse(failed['success'])
        self.assertFalse(recipe_matches(failed, Not(Effect('REFA'))))
        self.assertFalse(recipe_matches(failed, AllOf()))

    def test_advanced_scripted_removal_does_not_leave_a_result_atom(self):
        identity = 'SEFF:00012345:Test script'
        view = fixture((('REFA', identity), ('REFA', identity))).view()
        basic = brew(['I1', 'I2'], view=view)
        advanced = brew(['I1', 'I2'], view=view, player=Player(skill=50))
        self.assertTrue(recipe_matches(basic, Effect(identity)))
        self.assertFalse(recipe_matches(advanced, Effect(identity)))
        self.assertTrue(recipe_matches(advanced, AllOf((Effect('REFA'), Not(Effect(identity))))))
        self.assertEqual(advanced['removed_effects'][0]['effect_id'], identity)


if __name__ == '__main__':
    unittest.main()
