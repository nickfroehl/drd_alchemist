import copy
from dataclasses import FrozenInstanceError
import json
import unittest
from unittest.mock import patch

from alchemy_core.brew import Player, brew
from alchemy_core.catalog_access import CatalogAccess, Lens
from alchemy_core.effect_utility import EffectUtilityProfile, score_utility
from alchemy_core.ingredient_graph import build_graph
from alchemy_core.recipe_search import search_recipes


def final_result(*effects, **extra):
    return dict(mode='drd_formulas', success=True, effects=list(effects), **extra)


def realized(eid, magnitude=None, duration=None, **extra):
    return dict(effect_id=eid, magnitude=magnitude, duration=duration, **extra)


class EffectUtilityProfileTests(unittest.TestCase):
    def test_immutable_snapshot_and_strict_json_roundtrip(self):
        weights = {'FRDG': 3, 'FIDG': -2.5, 'FOAT:1': 0}
        profile = EffectUtilityProfile(weights)
        weights['FRDG'] = 999
        self.assertEqual(profile.weights['FRDG'], 3)
        with self.assertRaises(TypeError):
            profile.weights['FRDG'] = 4
        with self.assertRaises(FrozenInstanceError):
            profile.weights = {}
        self.assertEqual(EffectUtilityProfile.loads(profile.dumps()), profile)
        self.assertEqual(json.loads(profile.dumps()),
                         {'schema_version': 1, 'weights': {'FRDG': 3, 'FIDG': -2.5, 'FOAT:1': 0}})
        self.assertEqual(EffectUtilityProfile.loads(profile.dumps()).dumps(), profile.dumps())

    def test_programmatic_malformed_profiles(self):
        bad = [None, [], [('FRDG', 1)], {'': 1}, {'   ': 1}, {1: 1}]
        for value in [True, False, None, '1', [], {}, lambda: 1,
                      float('nan'), float('inf'), -float('inf'), 10**1000]:
            bad.append({'FRDG': value})
        for weights in bad:
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                EffectUtilityProfile(weights)

    def test_json_rejects_malformed_schema_and_weights(self):
        cases = ['not json', '[]', 'null', '{}',
                 '{"schema_version":1}',
                 '{"schema_version":1,"weights":{},"code":"anything"}',
                 '{"schema_version":1,"weights":{},"schema_version":1}',
                 '{"schema_version":1,"weights":{"FRDG":1,"FRDG":2}}']
        for version in [True, False, 0, 2, 1.0, '1', None]:
            cases.append(json.dumps(dict(schema_version=version, weights={})))
        for weights in [[], None, {'': 1}, {'FRDG': True}, {'FRDG': '2'},
                        {'FRDG': {'function': 'anything'}}]:
            cases.append(json.dumps(dict(schema_version=1, weights=weights)))
        for number in ['NaN', 'Infinity', '-Infinity', '1e999', '-1e999']:
            cases.append('{"schema_version":1,"weights":{"FRDG":' + number + '}}')
        for source in cases:
            with self.subTest(source=source), self.assertRaises(ValueError):
                EffectUtilityProfile.loads(source)

    def test_exact_script_identity_is_preserved(self):
        eid = 'SEFF:00013185:Felldew Effect'
        profile = EffectUtilityProfile({eid: -3})
        self.assertEqual(EffectUtilityProfile.loads(profile.dumps()).weights[eid], -3)


class EffectUtilityTests(unittest.TestCase):
    def test_ice_mage_signed_preferences_and_explanation(self):
        # Illustrative user preferences, not modeled combat values. Hostility is
        # intentionally opposite to utility for both damage and self-benefit.
        profile = EffectUtilityProfile({'FRDG': 4, 'FIDG': -3, 'REHE': -2, 'RSFR': 0})
        result = final_result(realized('FRDG', 2, 5, hostile=True),
                              realized('FIDG', 3, 4, hostile=True),
                              realized('REHE', 8, None, hostile=False),
                              realized('RSFR', 1, 10, hostile=False), kind='potion')
        snapshot = copy.deepcopy(result)
        score = score_utility(result, profile)
        self.assertEqual((score.positive, score.negative, score.net), (4, -5, -1))
        self.assertEqual([c.contribution for c in score.contributions], [4, -3, -2, 0])
        self.assertEqual([c.factor for c in score.contributions], [1]*4)
        self.assertFalse(any(c.used_default_weight for c in score.contributions))
        self.assertEqual(score.mode, 'presence')
        self.assertEqual(result, snapshot)
        with self.assertRaises(FrozenInstanceError):
            score.net = 10
        with self.assertRaises(FrozenInstanceError):
            score.contributions[0].weight = 10
        result['kind'] = 'poison'
        for effect in result['effects']:
            effect['hostile'] = not effect['hostile']
        self.assertEqual(score_utility(result, profile), score)

    def test_magnitude_duration_explanation_and_inapplicable_dimensions(self):
        result = final_result(realized('FRDG', 2, 5), realized('REHE', 8, None),
                              realized('PARA', None, 4), realized('CUDI', None, None))
        profile = EffectUtilityProfile({'FRDG': 3, 'REHE': -2, 'PARA': 1, 'CUDI': 7})
        score = score_utility(result, profile, mode='magnitude_duration')
        self.assertEqual([c.factor for c in score.contributions], [10, 8, 4, 1])
        self.assertEqual([c.contribution for c in score.contributions], [30, -16, 4, 7])
        self.assertEqual((score.positive, score.negative, score.net), (41, -16, 25))
        c = score.contributions[0]
        self.assertEqual((c.effect_id, c.weight, c.magnitude, c.duration), ('FRDG', 3, 2, 5))
        self.assertEqual(score.mode, 'magnitude_duration')

    def test_attribute_variants_no_code_or_name_fallback(self):
        profile = EffectUtilityProfile({'FOAT:1': 2, 'FOAT:2': -5, 'FOAT': 100})
        result = final_result(realized('FOAT:1', code='FOAT'), realized('FOAT:2', code='FOAT'))
        self.assertEqual(score_utility(result, profile).net, -3)
        for eid in ['FOAT:3', 'foat:1', 'Fortify Intelligence']:
            with self.subTest(eid=eid), self.assertRaises(KeyError):
                score_utility(final_result(realized(eid, code='FOAT')), profile)
        with self.assertRaises(KeyError):
            score_utility(result, EffectUtilityProfile({'FOAT': 100}))

    def test_missing_weight_fails_unless_explicit_neutral(self):
        result = final_result(realized('FRDG'), realized('FIDG'))
        profile = EffectUtilityProfile({'FRDG': 2})
        with self.assertRaises(KeyError):
            score_utility(result, profile)
        score = score_utility(result, profile, missing_weight=0)
        self.assertEqual(score.net, 2)
        self.assertEqual([c.used_default_weight for c in score.contributions], [False, True])
        self.assertEqual(score.contributions[1].weight, 0)
        with self.assertRaises(KeyError):
            score_utility(result, EffectUtilityProfile({}))
        self.assertEqual(score_utility(result, EffectUtilityProfile({}), missing_weight=0).net, 0)
        self.assertFalse(score_utility(final_result(realized('FRDG')),
                                      EffectUtilityProfile({'FRDG': 0})).contributions[0].used_default_weight)

    def test_invalid_modes_and_missing_weight_policies(self):
        result, profile = final_result(realized('FRDG')), EffectUtilityProfile({'FRDG': 1})
        for mode in ['magnitude', 'duration', '', None, [], 'PRESENCE']:
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                score_utility(result, profile, mode=mode)
        for policy in [None, True, False, 1, -1, 'zero', '0', {},
                       float('nan'), float('inf')]:
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                score_utility(result, profile, missing_weight=policy)
        with self.assertRaises(TypeError):
            score_utility(result, {'FRDG': 1})

    def test_full_successful_final_brew_only(self):
        profile = EffectUtilityProfile({'FRDG': 1})
        for result in [None, {}, final_result(), final_result(None), final_result({}),
                       final_result(realized('')), final_result(realized(None))]:
            with self.subTest(result=result), self.assertRaises(ValueError):
                score_utility(result, profile)
        for mode in ['projected_matching', 'basic_matching', 'full', None]:
            result = final_result(realized('FRDG'))
            result['mode'] = mode
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                score_utility(result, profile)
        for success in [False, None, 1, 'true']:
            result = final_result(realized('FRDG'))
            result['success'] = success
            with self.subTest(success=success), self.assertRaises(ValueError):
                score_utility(result, profile)
        result = final_result(realized('FRDG'))
        result['effects'] = {'FRDG': {}}
        with self.assertRaises(ValueError):
            score_utility(result, profile)

    def test_duplicate_realized_ids_are_errors_not_deduplicated(self):
        for mode in ['presence', 'magnitude_duration']:
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'Duplicate realized'):
                score_utility(final_result(realized('FRDG', 1, 1), realized('FRDG', 2, 3)),
                              EffectUtilityProfile({'FRDG': 1}), mode=mode)

    def test_absent_dimensions_not_silently_inapplicable(self):
        profile = EffectUtilityProfile({'FRDG': 1})
        for effect in [{'effect_id': 'FRDG'}, {'effect_id': 'FRDG', 'magnitude': None},
                       {'effect_id': 'FRDG', 'duration': 3}]:
            self.assertEqual(score_utility(final_result(effect), profile).net, 1)
            with self.subTest(effect=effect), self.assertRaisesRegex(ValueError, 'missing'):
                score_utility(final_result(effect), profile, mode='magnitude_duration')

    def test_invalid_dimensions_including_nonfinite_in_presence(self):
        profile = EffectUtilityProfile({'FRDG': 1})
        for key in ['magnitude', 'duration']:
            for value in [True, '2', [], -1, float('nan'), float('inf'), -float('inf'), 10**1000]:
                for mode in ['presence', 'magnitude_duration']:
                    effect = realized('FRDG', 2, 3)
                    effect[key] = value
                    with self.subTest(key=key, value=value, mode=mode), self.assertRaises(ValueError):
                        score_utility(final_result(effect), profile, mode=mode)

    def test_overflow_factor_contribution_and_signed_totals(self):
        cases = [(final_result(realized('FRDG', 1e308, 2)), {'FRDG': 0}, 'magnitude_duration'),
                 (final_result(realized('FRDG', 2, 1)), {'FRDG': 1e308}, 'magnitude_duration'),
                 (final_result(realized('FRDG'), realized('FIDG')),
                  {'FRDG': 1e308, 'FIDG': 1e308}, 'presence'),
                 (final_result(realized('FRDG'), realized('FIDG')),
                  {'FRDG': -1e308, 'FIDG': -1e308}, 'presence')]
        for result, weights, mode in cases:
            with self.subTest(weights=weights, mode=mode), self.assertRaises(ValueError):
                score_utility(result, EffectUtilityProfile(weights), mode=mode)

    def test_no_io_for_profile_roundtrip_and_scoring(self):
        result = final_result(realized('FRDG', 2, 3))
        with patch('builtins.open', side_effect=AssertionError('file IO')), \
             patch('pathlib.Path.read_text', side_effect=AssertionError('file IO')), \
             patch('sqlite3.connect', side_effect=AssertionError('database IO')):
            profile = EffectUtilityProfile.loads(EffectUtilityProfile({'FRDG': 2}).dumps())
            self.assertEqual(score_utility(result, profile, mode='magnitude_duration').net, 12)


class EffectUtilityBrewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.access = CatalogAccess.from_sqlite('alchemy.sqlite')
        cls.view = cls.access.view()

    def test_real_brew_expert_removal_changes_final_utility(self):
        profile = EffectUtilityProfile({'REFA': 1, 'DGAT:7': -8, 'FOAT:2': 2})
        before = brew(['Apple', 'CheeseWheel'], view=self.view, player=Player(skill=74))
        after = brew(['Apple', 'CheeseWheel'], view=self.view, player=Player(skill=75))
        self.assertEqual(score_utility(before, profile).net, -5)
        self.assertEqual(score_utility(after, profile).net, 3)
        self.assertEqual([e['effect_id'] for e in after['removed_effects']], ['DGAT:7'])
        # Removed effects do not even require weights.
        self.assertEqual(score_utility(after, EffectUtilityProfile({'REFA': 1, 'FOAT:2': 2})).net, 3)
        self.assertNotIn('DGAT:7', [c.effect_id for c in score_utility(after, profile).contributions])

    def test_two_vs_three_ingredients_no_graph_edge_doublecount(self):
        profile = EffectUtilityProfile({'REFA': 2})
        pair = brew(['Apple', 'Flour'], view=self.view, player=Player())
        triple = brew(['Apple', 'Flour', 'Breadloaf'], view=self.view, player=Player())
        graph = build_graph(self.view)
        ids = {self.view.resolve(i).ingredient_id for i in ['Apple', 'Flour', 'Breadloaf']}
        edges = [e for e in graph.edges if e.source in ids and e.target in ids and e.effect_id == 'REFA']
        self.assertEqual(len(edges), 3)
        self.assertEqual(score_utility(pair, profile).net, 2)
        self.assertEqual(score_utility(triple, profile).net, 2)
        self.assertEqual(len(score_utility(triple, profile).contributions), 1)
        # The real duration bonus is counted, but never three pairwise edges.
        score = score_utility(triple, profile, mode='magnitude_duration')
        effect = triple['effects'][0]
        self.assertEqual(score.net, 2 * effect['magnitude'] * effect['duration'])
        self.assertGreater(score.net, score_utility(pair, profile, mode='magnitude_duration').net)

    def test_per_item_master_yield_not_implicitly_scaled(self):
        result = brew(['Apple'], view=self.view, player=Player(skill=100))
        self.assertEqual(result['yield_per_set'], 2)
        score = score_utility(result, EffectUtilityProfile({'REFA': 3}))
        self.assertEqual(score.net, 3)
        self.assertEqual(score.net * result['yield_per_set'], 6)

    def test_plain_search_objective_closure(self):
        profile = EffectUtilityProfile({'REFA': 3})
        result = search_recipes(view=self.view, ingredients=['Apple', 'Flour', 'Breadloaf'],
                                player=Player(),
                                objective=lambda recipe: score_utility(recipe, profile).net)
        self.assertTrue(result.complete)
        self.assertEqual(result.evaluated_count, 3)
        self.assertEqual([r.score for r in result.recipes], [3, 3, 3])

    def test_real_projected_brew_rejected_without_hidden_fallback(self):
        view = self.access.view(Lens('opaque_unknown', self.access.profile(), b'test-private-key-16'))
        result = brew(['Apple', 'Flour'], view=view)
        self.assertEqual(result['mode'], 'projected_matching')
        self.assertTrue(result['has_shared_effects'])
        self.assertGreater(result['unknown_effect_count'], 0)
        with patch('sqlite3.connect', side_effect=AssertionError('hidden database lookup')):
            with self.assertRaisesRegex(ValueError, 'FULL'):
                score_utility(result, EffectUtilityProfile({'REFA': 1}), missing_weight=0)

    def test_real_basic_and_failed_brews_are_not_final_success(self):
        profile = EffectUtilityProfile({'REFA': 1})
        for result in [brew(['Apple', 'Flour'], view=self.view),
                       brew(['Apple', 'Flour'], view=self.view, player=Player(remove=('REFA',)))]:
            with self.assertRaises(ValueError):
                score_utility(result, profile)


if __name__ == '__main__':
    unittest.main()
