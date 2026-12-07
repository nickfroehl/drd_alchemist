"""Shared INGR decoder and optional local Creature Diversity extraction."""
from pathlib import Path
import struct
import tempfile
import unittest

from scripts.ingredient_records import inspect_plugin, parse_ingredient

ROOT = Path(__file__).resolve().parents[1]


def effect(code, av=8):
    return [('EFID', code), ('EFIT', struct.pack('<4s5I', code, 5, 0, 10, 0, av))]


def ingredient():
    return [('EDID', b'TestIngredient\0'), ('FULL', b'Test Ingredient\0'),
            ('DATA', struct.pack('<f', .5)), ('ENIT', struct.pack('<I4B', 10, 1, 0, 0, 0))]


def subrecord(tag, value):
    return tag.encode() + struct.pack('<H', len(value)) + value


def record(tag, fid, subs):
    payload = b''.join(subrecord(*entry) for entry in subs)
    return struct.pack('<4s4I', tag.encode(), len(payload), 0, fid, 0) + payload


class IngredientRecordTests(unittest.TestCase):
    def test_common_layout_and_raw_skill_actor_value(self):
        data = parse_ingredient(0x01001234, 0, ingredient() + effect(b'FOSK', 24), 'Test.esp')
        self.assertEqual((data['form_id'], data['name'], data['weight'], data['value']),
                         ('01001234', 'Test Ingredient', .5, 10))
        self.assertEqual(data['effects'][0], dict(code='FOSK', script='', custom_name='',
                         scit_hostile=None, magnitude=5, area=0, duration=10, range=0, raw_av=24))

    def test_script_effect_name_is_not_ingredient_name(self):
        script_info = struct.pack('<II4sB3x', 0x01001235, 0, b'REHE', 1)
        subs = ingredient() + effect(b'SEFF') + [('SCIT', script_info), ('FULL', b'Custom effect\0')]
        result = parse_ingredient(0x01001234, 0, subs, 'Test.esp')
        self.assertEqual(result['name'], 'Test Ingredient')
        self.assertEqual(result['effects'][0]['custom_name'], 'Custom effect')
        self.assertEqual(result['effects'][0]['script'], '01001235')
        self.assertEqual(result['effects'][0]['scit_hostile'], 1)

    def test_reject_deleted_missing_mismatched_and_duplicate_effect_data(self):
        with self.assertRaises(ValueError): parse_ingredient(1, 0x20, ingredient(), 'Test.esp')
        for effects in ([('EFID', b'REHE')], effect(b'REHE')[1:],
                        [('EFID', b'REHE'), effect(b'FOSK')[1]],
                        effect(b'REHE') + [effect(b'REHE')[1]]):
            with self.subTest(effects=effects), self.assertRaises(ValueError):
                parse_ingredient(1, 0, ingredient() + effects, 'Test.esp')

    def test_source_master_ids_are_not_save_load_order_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Test.esp'
            header = record('TES4', 0, [('MAST', b'Oblivion.esm\0')])
            path.write_bytes(header + record('INGR', 0x01001234, ingredient() + effect(b'REHE'))
                             + record('INGR', 0x00000456, ingredient() + effect(b'REHE')))
            data = inspect_plugin(path)
            self.assertEqual(data['masters'], ['Oblivion.esm'])
            self.assertEqual(data['ingredients'][0]['record_identity'], dict(plugin='Test.esp', local_id='001234'))
            self.assertEqual(data['ingredients'][1]['record_identity'], dict(plugin='Oblivion.esm', local_id='000456'))
            path.write_bytes(header + record('INGR', 0x02001234, ingredient()))
            with self.assertRaises(ValueError): inspect_plugin(path)

    def test_optional_local_creature_diversity(self):
        path = ROOT / 'sources/Creature Diversity.esp'
        if not path.exists():
            self.skipTest('Local ignored Creature Diversity source is not installed')
        data = inspect_plugin(path)
        self.assertEqual(data['masters'], ['Oblivion.esm'])
        self.assertEqual((data['ingredient_count'], data['effect_slot_count']), (21, 75))
        self.assertTrue(all(i['record_identity']['plugin'] == path.name for i in data['ingredients']))
        self.assertEqual({len(i['effects']) for i in data['ingredients']}, {2, 3, 4})
        self.assertEqual({e['raw_av'] for i in data['ingredients'] for e in i['effects'] if e['code'] == 'FOSK'}, {17, 22, 24})

    def test_optional_local_oblivion_uses_identical_decoder(self):
        path = ROOT / 'sources/Oblivion.esm'
        if not path.exists():
            self.skipTest('Local ignored Oblivion master is not installed')
        data = inspect_plugin(path)
        self.assertEqual(data['ingredient_count'], 173)
        self.assertTrue(all(i['record_identity']['plugin'] == path.name for i in data['ingredients']))
        apple = next(i for i in data['ingredients'] if i['editor_id'] == 'Dark10Apple')
        self.assertEqual(apple['effects'][0]['code'], 'SEFF')
        self.assertEqual(apple['effects'][0]['script'], '000C4319')


if __name__ == '__main__':
    unittest.main()
