import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from alchemy_core.brew import Player, brew
from alchemy_core.catalog_access import CatalogAccess
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from gui_server.api import create_app
from gui_server.service import Workbench
from gui_server.tests.fixtures import APPLE, BARLEY, CLOVER, NAMED, SECRET, SECRET_NAME, fixture_workbench


class CraftingTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'recipes.json'
        self.workbench, self.client, self.headers, self.context = self.launch()

    def launch(self, lens='full', *, base_only=False):
        view = fixture_workbench(lens).view
        if base_only:
            view = view.subset(lambda row: not row.si_editor_prefix)
        workbench = Workbench(view, base_only=base_only, recipes_path=self.path)
        client = TestClient(create_app(workbench, authority='testserver'))
        context = client.get('/api/v1/context').json()
        return workbench, client, {'X-View-Revision': context['viewRevision']}, context

    def draft(self, ids=(APPLE, BARLEY), **settings):
        return {'mode': 'full', 'ingredientIds': list(ids), 'settings': self.context['brewing']['defaults'] | settings}

    def post(self, draft):
        return self.client.post('/api/v1/brew-preview', json=draft, headers=self.headers)

    def save(self, draft, **fields):
        return self.client.post('/api/v1/recipes', json={'draft': draft, **fields}, headers=self.headers)

    def test_preview_matches_python_and_recomputes_cleanup_classification(self):
        normal = self.post(self.draft()).json()
        expected = brew([APPLE, BARLEY], view=self.workbench.view, player=Player())
        self.assertEqual(normal['kind'], 'potion')
        self.assertEqual(normal['baseGoldValue'], expected['base_gold_value'])
        self.assertEqual(normal['yieldPerSet'], expected['yield_per_set'])
        self.assertEqual([(e['id'], e['magnitude'], e['duration']) for e in normal['effects']],
                         [(e['effect_id'], e['magnitude'], e['duration']) for e in expected['effects']])
        self.assertEqual(normal['effects'][0]['contributors'][0]['ingredientId'], APPLE)
        cleaned = self.post(self.draft(skill=75)).json()
        self.assertIn('Expert', cleaned['removed'][0]['reason'])
        poison = self.post(self.draft(skill=75, remove=[NAMED])).json()
        self.assertEqual(poison['kind'], 'poison')
        self.assertEqual([e['id'] for e in poison['effects']], [SECRET])
        self.assertEqual(poison['removed'][0]['reason'], 'manual')
        master = self.post(self.draft(ids=[APPLE], skill=100)).json()
        self.assertEqual(master['yieldPerSet'], 2)
        self.assertEqual([e['id'] for e in master['effects']], [NAMED])
        no_effect = self.post(self.draft(ids=[APPLE, CLOVER], remove=[NAMED])).json()
        for key in ('kind', 'baseGoldValue', 'weight', 'yieldPerSet'):
            self.assertIsNone(no_effect[key])
        self.assertEqual(self.save(self.draft(ids=[APPLE, CLOVER], remove=[NAMED])).status_code, 400)

    def test_setup_needs_no_ingredients_and_matches_preview(self):
        draft = self.draft(skill=60, luck=75, fortify=15, mortar=25, retort=100)
        setup = self.client.post('/api/v1/brew-setup', json=draft['settings'], headers=self.headers)
        self.assertEqual(setup.status_code, 200)
        self.assertEqual(setup.json(), {'effectiveSkill': 85, 'removalBudget': 2})
        result = self.post(draft).json()
        self.assertEqual(setup.json(), {key: result[key] for key in setup.json()})
        override = self.client.post('/api/v1/brew-setup', json=draft['settings'] | {'effectiveSkill': 20}, headers=self.headers)
        self.assertEqual(override.json(), {'effectiveSkill': 20, 'removalBudget': 1})
        self.assertEqual(self.client.post('/api/v1/brew-setup', json=draft['settings']).status_code, 409)

    def test_rejects_bad_inputs_without_unmasked_fallback(self):
        for draft in (self.draft(ids=[APPLE]), self.draft(ids=[APPLE, APPLE]), self.draft(ids=['Fixture Apple', BARLEY]),
                      self.draft(ids=[APPLE, BARLEY, CLOVER], skill=0)):
            self.assertEqual(self.post(draft).status_code, 400)
        for draft in (self.draft(durationMult=1e99), self.draft(known=[]), self.draft(mortar=0), self.draft(luck='50')):
            self.assertEqual(self.post(draft).status_code, 422)
        self.assertEqual(self.client.post('/api/v1/brew-preview', json=self.draft()).status_code, 409)
        self.assertEqual(self.save(self.draft(), result={'baseGoldValue': 9999}).status_code, 422)
        self.assertFalse(self.path.exists())

    def test_library_survives_relaunch_and_only_overwrites_matching_version(self):
        first = self.save(self.draft(ids=[APPLE, CLOVER]), customName='Comparison').json()
        second = self.save(self.draft(ids=[APPLE, CLOVER], retort=50)).json()
        self.assertEqual(second['name'], second['result']['suggestedName'])
        self.assertNotEqual(first['id'], second['id'])
        self.assertGreater(second['result']['effects'][0]['duration'], first['result']['effects'][0]['duration'])
        _, other, headers, _ = self.launch()
        self.assertEqual(other.get('/api/v1/recipes', headers=headers).json(), [first, second])
        target = {'id': first['id'], 'version': first['version']}
        reply = self.save(self.draft(ids=[APPLE, CLOVER], retort=25), customName='Revised', overwrite=target)
        self.assertEqual(reply.status_code, 200, reply.text)
        updated = reply.json()
        self.assertEqual(updated['id'], first['id'])
        self.assertNotEqual(updated['version'], first['version'])
        self.assertEqual(self.save(self.draft(), overwrite=target).status_code, 409)
        self.assertEqual(other.get('/api/v1/recipes', headers=headers).json(), [updated, second])
        _, subset, headers, _ = self.launch(base_only=True)
        self.assertEqual(subset.get('/api/v1/recipes', headers=headers).json(), [])
        self.assertEqual(subset.post('/api/v1/recipes', json={'draft': self.draft(), 'overwrite': {'id': updated['id'], 'version': updated['version']}}, headers=headers).status_code, 409)

    def test_overwrite_lookup_and_unique_names_including_suggestions(self):
        a = self.save(self.draft(), customName=' Café ').json()
        b = self.save(self.draft()).json()
        target = lambda row: {k: row[k] for k in ('id', 'version')}
        self.assertEqual(a['name'], 'Café')
        self.assertEqual(self.save(self.draft(), customName='CAFE\u0301').status_code, 409)
        self.assertEqual(self.save(self.draft()).status_code, 409)
        self.assertEqual(self.save(self.draft(), customName=a['name'], overwrite=target(b)).status_code, 409)

        def resolve(name, fallback):
            return self.client.post('/api/v1/recipes/overwrite-target', headers=self.headers,
                                    json={'name': name, 'fallback': fallback})

        first = resolve(' CAFE\u0301 ', target(b)).json()
        self.assertEqual(first, target(a) | {'name': 'Café'})
        self.assertEqual(resolve('Renamed', target(b)).json(), target(b) | {'name': b['name']})
        new_b = self.save(self.draft(), customName='Renamed', overwrite=target(b)).json()
        self.assertEqual(new_b['id'], b['id'])
        self.assertEqual(resolve('Another name', target(b)).status_code, 409)

        # An old library may already have duplicates. Never choose one silently.
        existing = json.loads(self.path.read_text(encoding='utf-8'))
        next(iter(existing['partitions'].values()))[1]['name'] = a['name']
        self.path.write_text(json.dumps(existing), encoding='utf-8')
        self.assertIn('Several older recipes', resolve('Café', target(new_b)).json()['detail'])
        self.assertEqual(self.save(self.draft(), customName='Separate', overwrite=target(new_b)).status_code, 200)

    def test_delete_checks_scope_and_version_and_persists(self):
        a = self.save(self.draft(), customName='A').json()
        b = self.save(self.draft(), customName='B').json()
        path = f"/api/v1/recipes/{a['id']}"
        params = {'version': a['version']}
        _, subset, headers, _ = self.launch(base_only=True)
        self.assertEqual(subset.delete(path, params=params, headers=headers).status_code, 409)
        self.assertEqual(self.client.delete(path, params=params).status_code, 409)
        self.assertEqual(self.client.delete(path, params={'version': b['version']}, headers=self.headers).status_code, 409)
        response = self.client.delete(path, params=params, headers=self.headers)
        self.assertEqual(response.status_code, 204, response.text)
        self.assertEqual(response.content, b'')
        self.assertEqual(self.client.delete(path, params=params, headers=self.headers).status_code, 409)
        _, other, headers, _ = self.launch()
        self.assertEqual(other.get('/api/v1/recipes', headers=headers).json(), [b])

    def test_masked_routes_return_explicit_projected_fields_only(self):
        private = self.save(self.draft(), customName='Private saved brew').json()
        with patch('gui_server.crafting.DEFAULT_FORMULA_DATA', None):  # Masked calls must not load formulas.
            for lens in ('hide_unknown', 'opaque_unknown'):
                with self.subTest(lens=lens):
                    _, client, headers, context = self.launch(lens)
                    self.assertEqual(context['brewing'], {'mode': 'projected', 'defaults': None, 'tiers': [], 'formulaId': None, 'canSave': False})
                    named = client.post('/api/v1/brew-preview', headers=headers, json={'mode': 'projected', 'ingredientIds': [APPLE, CLOVER]})
                    self.assertEqual(named.json(), {'mode': 'projected', 'matches': [{'id': NAMED, 'name': 'Restore Fatigue', 'ingredientCount': 2}], 'unknownCount': 0})
                    unknown = client.post('/api/v1/brew-preview', headers=headers, json={'mode': 'projected', 'ingredientIds': [APPLE, BARLEY]})
                    if lens == 'opaque_unknown':
                        self.assertEqual(unknown.json(), {'mode': 'projected', 'matches': [], 'unknownCount': 2})
                        self.assertNotIn(SECRET_NAME, unknown.text)
                        self.assertNotIn('opaque:', unknown.text)
                    else:
                        self.assertEqual(unknown.status_code, 400)
                    self.assertEqual(client.post('/api/v1/brew-preview', json=self.draft(), headers=headers).status_code, 403)
                    self.assertEqual(client.post('/api/v1/brew-setup', json=self.draft()['settings'], headers=headers).status_code, 403)
                    self.assertEqual(client.post('/api/v1/recipes', json={'draft': self.draft()}, headers=headers).status_code, 403)
                    key = {'id': private['id'], 'version': private['version']}
                    self.assertEqual(client.post('/api/v1/recipes/overwrite-target', headers=headers,
                                                 json={'name': private['name'], 'fallback': key}).status_code, 403)
                    self.assertEqual(client.delete(f"/api/v1/recipes/{private['id']}", headers=headers,
                                                   params={'version': private['version']}).status_code, 403)
                    saved = client.get('/api/v1/recipes', headers=headers)
                    self.assertEqual(saved.status_code, 403)
                    self.assertNotIn('Private saved brew', saved.text)

    def test_menu_conversion_keeps_original_selected_ids_in_the_library(self):
        quest, ordinary = '00000004', '00000005'
        fatigue = CatalogEffect(1, NAMED, 'Restore Fatigue', NAMED, False)
        view = CatalogAccess(Catalog('converted-fixture', (
            CatalogIngredient(APPLE, 'FixtureApple', 'Fixture Apple', (fatigue,)),
            CatalogIngredient(quest, 'MG01Bonemeal', 'Quest Bonemeal', (fatigue,)),
            CatalogIngredient(ordinary, 'Bonemeal', 'Bonemeal', (fatigue,)),
        ))).view()
        workbench = Workbench(view, recipes_path=self.path)
        client = TestClient(create_app(workbench, authority='testserver'))
        headers = {'X-View-Revision': workbench.revision}
        response = client.post('/api/v1/recipes', json={'draft': self.draft(ids=[quest, APPLE])}, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved['draft']['ingredientIds'], [quest, APPLE])
        self.assertEqual(saved['result']['effects'][0]['contributors'][0]['ingredientId'], ordinary)
        self.assertIn('Alchemy-menu conversion', saved['result']['warnings'][0])
        duplicate = client.post('/api/v1/brew-preview', json=self.draft(ids=[quest, ordinary]), headers=headers)
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn('menu-converted', duplicate.text)
        subset = Workbench(view.subset(lambda row: row.ingredient_id != ordinary))
        restricted = TestClient(create_app(subset, authority='testserver'))
        response = restricted.post('/api/v1/brew-preview', json=self.draft(ids=[quest, APPLE]),
                                   headers={'X-View-Revision': subset.revision})
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(ordinary, response.text)

    def test_bad_library_is_not_overwritten(self):
        initial = json.dumps({'schemaVersion': 100, 'partitions': {}}).encode()
        self.path.write_bytes(initial)
        self.assertEqual(self.client.get('/api/v1/recipes', headers=self.headers).status_code, 503)
        self.assertEqual(self.save(self.draft()).status_code, 503)
        self.assertEqual(self.path.read_bytes(), initial)
