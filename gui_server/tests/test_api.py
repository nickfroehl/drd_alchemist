import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from alchemy_core.catalog_access import CatalogAccess
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from gui_server.__main__ import main
from gui_server.api import create_app
from gui_server.service import Workbench
from gui_server.tests.fixtures import APPLE, BARLEY, CLOVER, NAMED, SECRET, SECRET_NAME, fixture_artwork, fixture_workbench

AUTHORITY = '127.0.0.1:4173'
PREFIX = '/api/v1'


def client_for(workbench, dist=None):
    return TestClient(create_app(workbench, authority=AUTHORITY, dist=dist), base_url=f'http://{AUTHORITY}')


class ViewApiTests(unittest.TestCase):
    def snapshot(self, client, lens, scope='installed_master'):
        context = client.get(f'{PREFIX}/context')
        self.assertEqual(context.status_code, 200)
        self.assertEqual(context.headers['cache-control'], 'no-store')
        self.assertEqual(context.json()['lens'], lens)
        self.assertEqual(context.json()['scope'], scope)
        headers = {'X-View-Revision': context.json()['viewRevision']}
        results = {}
        for resource in ('ingredients', 'effects', 'graph'):
            response = client.get(f'{PREFIX}/{resource}', headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['cache-control'], 'no-store')
            self.assertIn('application/json', response.headers['content-type'])
            if lens != 'full':
                for hidden in (SECRET, SECRET_NAME, 'match_id', 'opaque:', 'fixture-key', 'hostile'):
                    self.assertNotIn(hidden, response.text)
            results[resource] = response.json()
        self.assertEqual({i['id'] for i in results['ingredients']}, set(results['graph']['vertexIds']))
        return results

    def test_shipped_catalog_deadly_poison_reaches_api(self):
        service = Workbench(CatalogAccess.from_sqlite().view())
        identity = 'SEFF:000C4319:Deadly Poison'
        with client_for(service) as client:
            context = client.get(f'{PREFIX}/context').json()
            self.assertEqual(context['catalogId'], service.view.catalog_id)
            headers = {'X-View-Revision': context['viewRevision']}
            effects = client.get(f'{PREFIX}/effects', headers=headers).json()
            self.assertEqual([e for e in effects if e['id'].startswith('SEFF:000C4319:')],
                             [{'id': identity, 'name': 'Deadly Poison', 'iconUrl': None}])
            matches = client.get(f'{PREFIX}/search/effects', params={'q': 'deadly poison'}, headers=headers)
            self.assertEqual(matches.json(), [identity])
            ingredients = client.get(f'{PREFIX}/ingredients', headers=headers).json()
            apple = next(i for i in ingredients if i['id'] == '000918F0')
            self.assertEqual(apple['effects'],
                             [{'slot': 1, 'id': identity, 'name': 'Deadly Poison', 'iconUrl': None}])

    def test_all_modes_use_only_selected_view(self):
        for lens in ('full', 'hide_unknown', 'opaque_unknown'):
            with self.subTest(lens=lens):
                service = fixture_workbench(lens)
                with patch('sqlite3.connect', side_effect=AssertionError('SQL bypass')):
                    with client_for(service) as client:
                        result = self.snapshot(client, lens)
                ingredients = {i['id']: i for i in result['ingredients']}
                named = {e['id'] for e in result['effects']}
                edges = result['graph']['edges']
                if lens == 'full':
                    self.assertEqual(named, {SECRET, NAMED})
                    self.assertEqual({edge['effectId'] for edge in edges}, {SECRET, NAMED})
                elif lens == 'hide_unknown':
                    self.assertEqual(set(ingredients), {APPLE, CLOVER})
                    self.assertEqual(named, {NAMED})
                    self.assertEqual(ingredients[APPLE]['effects'], [{'slot': 1, 'id': NAMED, 'name': 'Restore Fatigue', 'iconUrl': None}])
                    self.assertEqual([(e['source'], e['target'], e['effectId']) for e in edges], [(APPLE, CLOVER, NAMED)])
                else:
                    self.assertEqual(set(ingredients), {APPLE, BARLEY, CLOVER})
                    self.assertEqual(named, {NAMED})
                    self.assertEqual(ingredients[BARLEY]['effects'], [{'slot': n, 'id': None, 'name': None, 'iconUrl': None} for n in (1, 2)])
                    # NAMED is disclosed on Apple and Clover. It must not label their edges to Barley.
                    self.assertEqual([e['effectId'] for e in edges if BARLEY in (e['source'], e['target'])], [None] * 3)
                    self.assertEqual([e['effectId'] for e in edges if e['source'] == APPLE and e['target'] == CLOVER], [NAMED])

    def test_empty_and_restricted_views_do_not_grow(self):
        with client_for(fixture_workbench('hide_unknown', empty=True)) as client:
            result = self.snapshot(client, 'hide_unknown')
            self.assertEqual(result['ingredients'], [])
            self.assertEqual(result['effects'], [])
            self.assertEqual(result['graph']['edges'], [])
        scope = fixture_workbench('hide_unknown').view.subset(lambda i: not i.si_editor_prefix)
        with client_for(Workbench(scope, base_only=True)) as client:
            result = self.snapshot(client, 'hide_unknown', 'non_se_prefix')
            self.assertEqual(result['graph']['vertexIds'], [APPLE])
            self.assertEqual(result['graph']['edges'], [])

    def test_revision_is_per_view_and_cannot_override_lens(self):
        masked = fixture_workbench('hide_unknown')
        full = fixture_workbench()
        self.assertEqual(masked.view.catalog_id, full.view.catalog_id)
        with client_for(masked) as client:
            for headers in ({}, {'X-View-Revision': full.revision}):
                for path in ('ingredients', 'effects', 'graph', 'search/ingredients', 'search/effects'):
                    self.assertEqual(client.get(f'{PREFIX}/{path}', headers=headers).status_code, 409)
                for path in ('filter/ingredients', 'filter/edges'):
                    response = client.post(f'{PREFIX}/{path}', headers=headers, json={'mode': 'text', 'query': 'id:DGHE'})
                    self.assertEqual(response.status_code, 409)
            result = client.get(f'{PREFIX}/ingredients?lens=full&database=alchemy.sqlite',
                                headers={'X-View-Revision': masked.revision})
            self.assertEqual(result.status_code, 200)
            self.assertNotIn(SECRET_NAME, result.text)
            self.assertNotIn(BARLEY, result.text)

    def test_server_serves_only_app_assets_and_rejects_other_origins(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            (dist / 'assets').mkdir()
            (dist / 'assets' / 'app.js').write_text('/* app */', encoding='utf8')
            (dist / 'index.html').write_text('<title>Workbench</title>', encoding='utf8')
            (dist / 'spike-catalog.json').write_text(SECRET_NAME, encoding='utf8')
            with client_for(fixture_workbench('hide_unknown'), dist) as client:
                self.assertEqual(client.get('/').status_code, 200)
                self.assertEqual(client.get('/assets/app.js').status_code, 200)
                for path in ('/spike-catalog.json', '/alchemy.sqlite', '/data/ingredients.csv', '/.local/oblivion-icons/manifest.json', '/openapi.json'):
                    self.assertEqual(client.get(path).status_code, 404)
                self.assertEqual(client.get('/assets/%2E%2E/spike-catalog.json').status_code, 404)
                for headers in ({'host': 'other.test'}, {'origin': 'http://127.0.0.1:9999'}, {'sec-fetch-site': 'same-site'}):
                    self.assertEqual(client.get(f'{PREFIX}/context', headers=headers).status_code, 403)

    def test_artwork_grants_only_visible_records_and_rotates_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            icons = Path(tmp)
            fixture_artwork(icons)
            with client_for(fixture_workbench(icons_dir=icons)) as client:
                full = self.snapshot(client, 'full')
                full_ingredients = {row['id']: row for row in full['ingredients']}
                full_effects = {row['id']: row for row in full['effects']}
                secret_url = full_effects[SECRET]['iconUrl']
                self.assertEqual(client.get(secret_url).headers['content-type'], 'image/png')
                old_ingredient_url = full_ingredients[BARLEY]['iconUrl']

            real_read = Path.read_bytes
            for lens in ('hide_unknown', 'opaque_unknown'):
                with self.subTest(lens=lens):
                    def check_read(path):
                        self.assertNotEqual(path.name, f'{SECRET.lower()}.png')
                        if lens == 'hide_unknown':
                            self.assertNotEqual(path.name, 'fixturebarley.png')
                        return real_read(path)

                    with patch.object(Path, 'read_bytes', check_read):
                        masked = fixture_workbench(lens, icons_dir=icons)
                    with client_for(masked) as client:
                        result = self.snapshot(client, lens)
                        ingredients = {row['id']: row for row in result['ingredients']}
                        effect = result['effects'][0]
                        self.assertEqual(effect['id'], NAMED)
                        self.assertEqual(ingredients[APPLE]['effects'][0]['iconUrl'], effect['iconUrl'])
                        for url in (ingredients[APPLE]['iconUrl'], ingredients[CLOVER]['iconUrl'], effect['iconUrl']):
                            self.assertRegex(url, r'^/api/v1/icons/[A-Za-z0-9_-]+$')
                            response = client.get(url)  # Plain <img> requests have no revision header.
                            self.assertTrue(response.content.startswith(b'\x89PNG'))
                            self.assertEqual(response.headers['cache-control'], 'no-store')
                        if lens == 'opaque_unknown':
                            self.assertTrue(ingredients[BARLEY]['iconUrl'])
                            self.assertTrue(all(slot['iconUrl'] is None for slot in ingredients[BARLEY]['effects']))
                        for url in (secret_url, old_ingredient_url, f'{PREFIX}/icons/{SECRET}', f'{PREFIX}/icons/{BARLEY}',
                                    f'{PREFIX}/icons/manifest.json', '/assets/fixturebarley.png'):
                            self.assertEqual(client.get(url).status_code, 404)
                        self.assertEqual(client.get(effect['iconUrl'], headers={'origin': 'http://127.0.0.1:9000'}).status_code, 403)

    def test_missing_artworks_and_manifest_path_escape_leave_placeholders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / 'icons'
            cache.mkdir()
            fixture_artwork(cache)
            (root / 'outside.png').write_bytes(b'\x89PNG\r\n\x1a\n')
            manifest = cache / 'manifest.json'
            rows = json.loads(manifest.read_text(encoding='utf8'))
            rows['INGR:FixtureApple']['icon'] = r'..\..\..\..\..\outside.dds'
            manifest.write_text(json.dumps(rows), encoding='utf8')
            service = fixture_workbench('hide_unknown', icons_dir=cache)
            self.assertIsNone(service.artwork.ingredient_url(APPLE))
            self.assertIsNone(fixture_workbench(icons_dir=root / 'absent').artwork.ingredient_url(APPLE))

    def test_text_search_and_effect_filters_respect_membership_and_disclosure(self):
        for lens in ('full', 'hide_unknown', 'opaque_unknown'):
            workbench = fixture_workbench(lens)
            with (self.subTest(lens=lens), client_for(workbench) as client,
                  patch('sqlite3.connect', side_effect=AssertionError('SQL bypass'))):
                headers = {'X-View-Revision': client.get(f'{PREFIX}/context').json()['viewRevision']}
                graph = client.get(f'{PREFIX}/graph', headers=headers).json()
                edges = {e['id']: e for e in graph['edges']}

                def search(kind, query, **params):
                    return client.get(f'{PREFIX}/search/{kind}', headers=headers, params={'q': query, **params})

                def apply(kind, **body):
                    return client.post(f'{PREFIX}/filter/{kind}', headers=headers, json=body)

                self.assertEqual(search('ingredients', 'Fixtuer Apple', fuzzy=True).json(), [APPLE])
                self.assertEqual(search('ingredients', 'FixtureApple').json(), [APPLE])
                self.assertEqual(search('effects', 'restore AND fatig').json(), [NAMED])
                self.assertEqual(search('effects', 'harmful').json(), [SECRET] if lens == 'full' else [])
                self.assertEqual(search('ingredients', '(').status_code, 400)

                spec = {'mode': 'text', 'query': f'id:{NAMED} AND "{SECRET_NAME}"'}
                self.assertEqual(apply('ingredients', **spec).json(), [APPLE, BARLEY] if lens == 'full' else [])
                both = [edges[id] for id in apply('edges', **spec).json()]
                self.assertEqual({(e['source'], e['target'], e['effectId']) for e in both},
                                 {(APPLE, BARLEY, NAMED), (APPLE, BARLEY, SECRET)} if lens == 'full' else set())
                checks = {'mode': 'checks', 'combine': 'any', 'effectIds': [NAMED]}
                self.assertEqual(apply('ingredients', **checks).json(),
                                 apply('ingredients', mode='text', query='"Restore Fatigue"').json())
                named_matches = apply('ingredients', mode='text', query=f'NOT id:{NAMED}').json()
                self.assertEqual(named_matches, [BARLEY] if lens == 'opaque_unknown' else [])
                shared_named = apply('edges', mode='text', query=f'NOT NOT id:{NAMED}').json()
                self.assertEqual(set(shared_named), {id for id, edge in edges.items() if edge['effectId'] == NAMED})
                self.assertEqual(set(apply('edges', mode='checks', combine='any', effectIds=[]).json()), set(edges))
                self.assertEqual(apply('edges', mode='text', query='NOT (').status_code, 400)
                self.assertEqual(apply('ingredients', mode='text', query='@unknown').status_code, 400)
                unknown = [edges[id] for id in apply('edges', mode='text', query='@unknown').json()]
                self.assertEqual(len(unknown), 3 if lens == 'opaque_unknown' else 0)
                self.assertTrue(all(edge['effectId'] is None for edge in unknown))
                self.assertEqual(apply('edges', mode='checks', combine='all',
                                       effectIds=['not-visible']).status_code, 400)

    def test_quoted_complete_name_does_not_also_match_longer_effect_names(self):
        access = CatalogAccess(Catalog('fixture-catalog', (
            CatalogIngredient(APPLE, 'FixtureApple', 'Fixture Apple', (CatalogEffect(1, 'SHLD', 'Shield'),)),
            CatalogIngredient(BARLEY, 'FixtureBarley', 'Fixture Barley', (CatalogEffect(1, 'FISH', 'Fire Shield'),)),
        )))
        with client_for(Workbench(access.view())) as client:
            headers = {'X-View-Revision': client.get(f'{PREFIX}/context').json()['viewRevision']}
            for query, expected in (('"Shield"', [APPLE]), ('Shield', [APPLE, BARLEY]), ('"Fire Sh"', [BARLEY])):
                with self.subTest(query=query):
                    response = client.post(f'{PREFIX}/filter/ingredients', headers=headers, json={'mode': 'text', 'query': query})
                    self.assertEqual(response.json(), expected)

    def test_failed_masked_startup_does_not_serve_full_mode(self):
        with patch('sys.argv', ['gui_server', '--lens', 'hide_unknown']), patch('gui_server.__main__.serve') as serve:
            with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                main()
        serve.assert_not_called()
        self.assertIn('Masked lens requires', err.getvalue())


if __name__ == '__main__':
    unittest.main()
