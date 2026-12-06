"""Regressions for effect_queries' visible-membership-only Boolean search."""
from dataclasses import FrozenInstanceError, asdict
import json
import unittest
from unittest.mock import patch

from alchemy_core.catalog_access import CatalogAccess, Lens, UnsupportedViewOperation
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from alchemy_core.effect_queries import (AllOf, AnyOf, Effect, EffectQueryResult, Not,
                            VISIBLE_MEMBERSHIP, search_ingredients)


X, Y, Z, W = '00000001', '00000002', '00000003', '00000004'
KEY = b'effect-query-test-key-only'


def fixture():
    # Deliberately unsorted, with a repeated membership and an empty ingredient.
    return Catalog('effect-query-fixture', (
        CatalogIngredient(Z, 'Zed', 'Zed', (CatalogEffect(1, 'B', 'Secret B'),)),
        CatalogIngredient(W, 'Empty', 'Empty', ()),
        CatalogIngredient(Y, 'Yam', 'Yam', (
            CatalogEffect(1, 'A', 'Effect A'), CatalogEffect(2, 'C', 'Effect C'))),
        CatalogIngredient(X, 'Ex', 'Ex', (
            CatalogEffect(1, 'A', 'Effect A'), CatalogEffect(2, 'B', 'Secret B'),
            CatalogEffect(3, 'A', 'Effect A'))),
    ))


class EffectQueriesTests(unittest.TestCase):
    def setUp(self):
        self.access = CatalogAccess(fixture())
        self.profile = self.access.profile([(X, 1), (Y, 2), (Z, 1)])
        self.views = (
            self.access.view(),
            self.access.view(Lens('hide_unknown', self.profile)),
            self.access.view(Lens('opaque_unknown', self.profile, KEY)),
        )

    def ids(self, view, expression):
        return tuple(i.ingredient_id for i in search_ingredients(view, expression).matches)

    def test_identical_entry_point_across_all_lenses(self):
        expression = AllOf((Effect('A'), Not(Effect('B'))))
        for view, expected in zip(self.views, ((Y,), (X,), (X,))):
            with self.subTest(scheme=view.scheme):
                with patch('sqlite3.connect', side_effect=AssertionError('database fallback')):
                    result = search_ingredients(view, expression)
                self.assertIsInstance(result, EffectQueryResult)
                self.assertEqual(tuple(i.ingredient_id for i in result.matches), expected)
                self.assertEqual(result.catalog_id, view.catalog_id)
                self.assertEqual(result.scheme, view.scheme)
                self.assertEqual(result.semantics, VISIBLE_MEMBERSHIP)
                self.assertEqual(result.expression, expression)
                self.assertTrue(all(i in view.ingredients() for i in result.matches))

    def test_named_ids_do_not_promote_opaque_occurrences(self):
        full, hidden, opaque = self.views
        self.assertEqual(self.ids(full, Effect('A')), (X, Y))
        self.assertEqual(self.ids(hidden, Effect('A')), (X,))
        self.assertEqual(self.ids(opaque, Effect('A')), (X,))
        token = opaque.inspect(X).effects[0].match_id
        self.assertEqual(self.ids(opaque, Effect(token)), (X, Y))
        self.assertEqual(self.ids(full, Effect(token)), ())
        self.assertEqual(self.ids(hidden, Effect(token)), ())
        self.assertEqual(self.ids(opaque, AllOf((Effect('A'), Effect(token)))), (X,))
        self.assertEqual(self.ids(opaque, AnyOf((Effect('A'), Effect(token)))), (X, Y))
        self.assertEqual(self.ids(opaque, AllOf((Effect(token), Not(Effect('A'))))), (Y,))

    def test_opaque_search_does_not_reveal_a_global_name(self):
        view = self.views[2].subset(lambda i: i.ingredient_id in (X, Y))
        token = view.inspect(X).effects[1].match_id
        result = search_ingredients(view, Effect(token))
        self.assertEqual(tuple(i.ingredient_id for i in result.matches), (X,))
        text = json.dumps(asdict(result))
        self.assertNotIn('Secret B', text)
        self.assertNotIn('"B"', text)
        self.assertIsNone(result.matches[0].effects[1].effect_id)
        self.assertIsNone(result.matches[0].effects[1].name)
        self.assertEqual(self.ids(view, Effect('B')), ())

    def test_and_or_not_nested(self):
        view = self.views[0]
        a, b, c = Effect('A'), Effect('B'), Effect('C')
        cases = (
            (AllOf((a, b)), (X,)),
            (AnyOf((a, b)), (X, Y, Z)),
            (Not(a), (Z, W)),
            (Not(Not(a)), (X, Y)),
            (AllOf((AnyOf((a, b)), Not(AllOf((a, b))))), (Y, Z)),
            (Not(AnyOf((AllOf((a, b)), c))), (Z, W)),
            (AllOf((a, Not(a))), ()),
            (AnyOf((a, Not(a))), (X, Y, Z, W)),
        )
        for expression, expected in cases:
            with self.subTest(expression=expression):
                self.assertEqual(self.ids(view, expression), expected)

    def test_not_is_not_a_claim_of_real_absence(self):
        full, hidden, opaque = self.views
        self.assertNotIn(X, self.ids(full, Not(Effect('B'))))
        for view in (hidden, opaque):
            # X really has B, but this occurrence is not named in these views.
            self.assertIn(X, self.ids(view, Not(Effect('B'))))
        # hide_unknown omits W entirely; complement must not restore it.
        self.assertEqual(self.ids(hidden, Not(AnyOf())), (X, Y, Z))
        self.assertEqual(self.ids(opaque, Not(AnyOf())), (X, Y, Z, W))

    def test_empty_expressions_and_duplicates_are_explicit(self):
        for view in self.views:
            with self.subTest(scheme=view.scheme):
                universe = tuple(sorted(i.ingredient_id for i in view.ingredients()))
                self.assertEqual(self.ids(view, AllOf()), universe)
                self.assertEqual(self.ids(view, AnyOf()), ())
                self.assertEqual(self.ids(view, Not(AllOf())), ())
                self.assertEqual(self.ids(view, Not(AnyOf())), universe)
                for operator in (AllOf, AnyOf):
                    self.assertEqual(self.ids(view, operator((Effect('A'), Effect('A')))),
                                     self.ids(view, Effect('A')))
                self.assertEqual(self.ids(view, AnyOf((AllOf(), Effect('A')))), universe)
        self.assertEqual(self.ids(self.views[0], Effect('A')), (X, Y))

    def test_scope_is_exactly_supplied_view_subset(self):
        for original in self.views:
            view = original.subset(lambda i: i.ingredient_id in (X, Z))
            self.assertEqual(self.ids(view, AllOf()), (X, Z))
            self.assertEqual(self.ids(view, Not(Effect('A'))), (Z,))
            self.assertEqual(self.ids(view, Effect('C')), ())
            empty = view.subset(lambda i: False)
            for expression in (AllOf(), AnyOf(), Not(Effect('A')), Effect('B')):
                self.assertEqual(self.ids(empty, expression), ())

    def test_empty_discovery_uses_lens_universe(self):
        profile = self.access.profile()
        hidden = self.access.view(Lens('hide_unknown', profile))
        opaque = self.access.view(Lens('opaque_unknown', profile, KEY))
        self.assertEqual(self.ids(hidden, Not(Effect('A'))), ())
        self.assertEqual(self.ids(opaque, Not(Effect('A'))), (X, Y, Z, W))
        self.assertTrue(all(e.effect_id is None for i in
                            search_ingredients(opaque, AllOf()).matches for e in i.effects))

    def test_unknown_ids_do_not_probe_existence_or_resolve_names(self):
        for view in self.views:
            for identity in ('unavailable-id', 'opaque:unavailable-token', 'a', 'SecretB'):
                self.assertEqual(self.ids(view, Effect(identity)), ())
            self.assertEqual(self.ids(view, Not(Effect('unavailable-id'))),
                             self.ids(view, AllOf()))
        # A single-word visible name still isn't an effect identity.
        access = CatalogAccess(Catalog('name-test', (CatalogIngredient(X, 'X', 'X', (
            CatalogEffect(1, 'REFA', 'Fatigue', 'CODE'),)),)))
        for identity in ('Fatigue', 'CODE', 'refa', 'REF'):
            self.assertEqual(self.ids(access.view(), Effect(identity)), ())
        self.assertEqual(self.ids(access.view(), Effect('REFA')), (X,))

    def test_ast_and_result_are_immutable(self):
        operands = [Effect('A')]
        expression = AllOf(operands)
        operands.append(Effect('B'))
        self.assertEqual(expression.operands, (Effect('A'),))
        self.assertEqual(AnyOf([Effect('A')]).operands, (Effect('A'),))
        result = search_ingredients(self.views[2], expression)
        for value, field, replacement in (
            (expression, 'operands', ()), (Effect('A'), 'identity', 'B'),
            (Not(expression), 'operand', Effect('B')), (result, 'matches', ()),
            (result.matches[0], 'name', 'changed'),
            (result.matches[0].effects[0], 'name', 'changed'),
        ):
            with self.assertRaises(FrozenInstanceError):
                setattr(value, field, replacement)
        self.assertIsInstance(hash(expression), int)
        self.assertIsInstance(hash(result), int)

    def test_deterministic_order_and_no_input_mutation(self):
        view = self.views[0]
        before = asdict(view.projection)
        first = search_ingredients(view, AnyOf((Effect('B'), Effect('A'), AllOf())))
        second = search_ingredients(view, AnyOf((AllOf(), Effect('A'), Effect('B'))))
        self.assertEqual(first.matches, second.matches)
        self.assertEqual(tuple(i.ingredient_id for i in first.matches), (X, Y, Z, W))
        self.assertEqual(asdict(view.projection), before)
        self.assertEqual(first, search_ingredients(view, first.expression))

    def test_scripted_identity_can_include_its_exact_display_label(self):
        identity = 'SEFF:00012345:Scripted effect (variant)'
        access = CatalogAccess(Catalog('scripted', (CatalogIngredient(X, 'Ex', 'Ex', (
            CatalogEffect(1, identity, 'Scripted effect (variant)'),)),)))
        self.assertEqual(self.ids(access.view(), Effect(identity)), (X,))

    def test_invalid_identifiers(self):
        for identity in ('', ' ', 'A B', '\tA', 'A\n', 'opaque:'):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                Effect(identity)
        for identity in (None, 1, True, [], {}):
            with self.subTest(identity=identity), self.assertRaises(TypeError):
                Effect(identity)

    def test_invalid_ast_and_unsupported_semantics_fail_explicitly(self):
        class CustomEffect(Effect):
            pass

        for invalid in ('A', {'effect': 'A'}, True, None, lambda: True, CustomEffect('A')):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    search_ingredients(self.views[0], invalid)
                for constructor in (AllOf, AnyOf):
                    with self.assertRaises(TypeError):
                        constructor((Effect('A'), invalid))
                with self.assertRaises(TypeError):
                    Not(invalid)
        for operator in (AllOf, AnyOf):
            with self.assertRaises(TypeError):
                operator(None)
        for semantics in ('real_absence', 'craftable', 'full_world', '', None):
            for view in self.views:
                with self.assertRaises(UnsupportedViewOperation):
                    search_ingredients(view, Effect('A'), semantics=semantics)
        with self.assertRaises(TypeError):
            search_ingredients(self.access, Effect('A'))

    def test_search_never_loads_database_for_any_operation(self):
        with patch('sqlite3.connect', side_effect=AssertionError('database fallback')), \
             patch.object(CatalogAccess, 'from_sqlite', side_effect=AssertionError('catalog fallback')):
            for view in self.views:
                for expression in (Effect('A'), Effect('missing'), AllOf(), AnyOf(),
                                   Not(Effect('B')), AllOf((AnyOf((Effect('A'), Effect('C'))),
                                                          Not(Effect('B'))))):
                    search_ingredients(view, expression)


if __name__ == '__main__':
    unittest.main()
