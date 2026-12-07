"""Synthetic binary fixtures only; never commit real character saves."""
import struct
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from alchemy_core.discovery import Catalog, CatalogIngredient, CatalogEffect, project, match_projection
from alchemy_core.save_import import (Reader, SaveData, SaveImportError, read_ess,
    read_obse, discovery_from_save, inventory_deltas, import_save)
from scripts.import_save import ingredient_counts, player_base_inventory


def pack(fmt, *values):
    return struct.pack('<' + fmt, *values)


def chunk(tag, body=b'', version=1):
    return pack('4sII', tag, version, len(body)) + body


def fixture():
    # DRD is intentionally not at its source-plugin index (1).
    plugins = ('Oblivion.esm', 'Other.esp', 'De Rerum Dirennis.esp')
    variables = pack('H', 5) + b''.join(pack('HHd', 0x27 + n, 0, 10 + n) for n in range(4))
    variables += pack('HHI', 2, 0xF000, 1) + b'\0'
    player = bytes(28 + 876 + 1) + pack('H', 2)
    # One ingredient has a stolen substack; extras do not add to stack total.
    player += pack('IiI', 1, 7, 1) + pack('HBIBH', 2, 0x27, 2, 0x2A, 3)
    player += pack('IiI', 2, -1, 0)
    records = {0x02000ED3: (59, 0x08000000, 125, variables),
               0x14: (50, 0x08000004, 125, player)}
    save = SaveData(plugins, records, (0, 0x123, 0x456))
    arrays = {10 + n: (2, 1, 1, b'\2', [(0., 2, 0x123)] if n == 0 else []) for n in range(4)}
    return save, arrays


def ess_bytes(save):
    header = b'TES4SAVEGAME' + bytes((0, 125)) + bytes(16) + pack('II', 125, 0)
    plugins = pack('B', len(save.plugins)) + b''.join(pack('B', len(p)) + p.encode() for p in save.plugins)
    pre = bytes(32) + pack('H', 0) + bytes(8) + bytes(8) + bytes(8)
    records = b''.join(pack('IBIBH', fid, kind, flags, version, len(data)) + data
                       for fid, (kind, flags, version, data) in save.records.items())
    prefix = header + plugins
    pointer = len(prefix) + 8 + len(pre) + len(records) + 4
    return (prefix + pack('II', pointer, len(save.records)) + pre + records + bytes(4)
            + pack('I', len(save.form_ids)) + b''.join(pack('I', f) for f in save.form_ids) + bytes(4))


def obse_bytes(arrays):
    chunks = chunk(b'SVRA')
    for aid, (owner, kt, packed, refs, elements) in arrays.items():
        body = pack('BIBBI', owner, aid, kt, packed, len(refs)) + refs + pack('I', len(elements))
        for key, kind, fid in elements:
            body += pack('dBI', key, kind, fid)
        chunks += chunk(b'RVRA', body)
    chunks += chunk(b'EVRA')
    return pack('4sIHHII', b'OBSE', 1, 22, 15, 0x010201A0, 1) + pack('III', 0x1400, len(arrays) + 2, len(chunks)) + chunks


class SaveImportTests(unittest.TestCase):
    def setUp(self):
        self.save, self.arrays = fixture()
        self.catalog = Catalog('synthetic', (
            CatalogIngredient('00000123', 'x', 'X', (CatalogEffect(1, 'A', 'A'), CatalogEffect(2, 'B', 'B')), 'Oblivion.esm'),
            CatalogIngredient('00000456', 'y', 'Y', (CatalogEffect(1, 'S', 'Scripted', 'SEFF'),), 'Oblivion.esm')))

    def test_complete_binary_round_trip_and_files(self):
        self.assertEqual(read_ess(ess_bytes(self.save)), self.save)
        self.assertEqual(read_obse(obse_bytes(self.arrays)), self.arrays)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'save.ess'
            p.write_bytes(ess_bytes(self.save))
            p.with_suffix('.obse').write_bytes(obse_bytes(self.arrays))
            result = import_save(p, self.catalog)
        self.assertEqual(result.profile.discovered, {('00000123', 1), ('00000456', 1)})
        self.assertEqual(result.ingredient_deltas, {'00000123': 7, '00000456': -1})

    def test_every_truncation_rejected(self):
        for reader, data in ((read_ess, ess_bytes(self.save)), (read_obse, obse_bytes(self.arrays))):
            for n in range(len(data)):
                with self.subTest(reader=reader.__name__, length=n), self.assertRaises(SaveImportError):
                    reader(data[:n])

    def test_unsupported_versions_and_trailing(self):
        for reader, data, offset in ((read_ess, ess_bytes(self.save), 13), (read_obse, obse_bytes(self.arrays), 4)):
            bad = bytearray(data)
            bad[offset] = 99
            with self.assertRaises(SaveImportError): reader(bad)
            with self.assertRaises(SaveImportError): reader(data + b'x')

    def test_missing_uninitialized_or_wrong_arrays_fail(self):
        for n in range(4):
            arrays = dict(self.arrays)
            del arrays[10 + n]
            with self.assertRaises(SaveImportError): discovery_from_save(self.save, arrays, self.catalog)
        for replacement in ((1, 1, 1, b'\2', []), (2, 3, 0, b'\2', []),
                            (2, 1, 1, b'\2', [(0., 1, 123)]),
                            (2, 1, 1, b'\2', [(1., 2, 123)])):
            with self.subTest(array=replacement), self.assertRaises(SaveImportError):
                discovery_from_save(self.save, {**self.arrays, 10: replacement}, self.catalog)

    def test_outside_catalog_not_silently_mapped_by_local_id(self):
        arrays = {**self.arrays, 10: (2, 1, 1, b'\2', [(0., 2, 0x01000123)])}
        p, outside = discovery_from_save(self.save, arrays, self.catalog)
        self.assertNotIn(('00000123', 1), p.discovered)
        self.assertEqual(outside, ('other.esp:000123',))

    def test_bad_iref_and_unknown_property_fail(self):
        with self.assertRaises(SaveImportError): self.save.resolve(9)
        records = dict(self.save.records)
        kind, flags, version, payload = records[20]
        payload = bytearray(payload)
        payload[28 + 876 + 1 + 2 + 12 + 2] = 0xFE
        records[20] = (kind, flags, version, payload)
        with self.assertRaises(SaveImportError):
            inventory_deltas(SaveData(self.save.plugins, records, self.save.form_ids))

    def test_signed_inventory_deltas_and_baseline(self):
        deltas = inventory_deltas(self.save)
        self.assertEqual(deltas[('oblivion.esm', 0x456)], -1)
        counts = ingredient_counts(self.catalog, {'00000123': 7, '00000456': -1}, {('oblivion.esm', 0x456): 2})
        self.assertEqual(counts, {'00000123': 7, '00000456': 1})
        with self.assertRaises(SaveImportError): ingredient_counts(self.catalog, {'00000456': -1}, {})
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SaveImportError): player_base_inventory(self.save, [Path(d)])

    def test_winning_player_override_and_plugin_reference_remap(self):
        def plugin_records(path):
            name = path.name
            masters = [] if name == 'Oblivion.esm' else [('MAST', b'Oblivion.esm\0')]
            yield 'TES4', 0, 0, masters
            if name in ('Oblivion.esm', 'Other.esp'):
                # Last NPC_ override replaces inventory, rather than adding to it.
                yield 'NPC_', 7, 0, [('CNTO', pack('Ii', 0x456, 2 if name == 'Other.esp' else 1))]
        with tempfile.TemporaryDirectory() as d:
            for name in self.save.plugins:
                (Path(d) / name).touch()
            with patch('scripts.import_save.records', plugin_records):
                self.assertEqual(player_base_inventory(self.save, [Path(d)]), {('oblivion.esm', 0x456): 2})

    def test_supported_drd_layout_matches_preserved_plugin(self):
        from scripts.tes4 import records, text
        path = Path(__file__).resolve().parents[1] / 'sources/drd/De Rerum Dirennis.esp'
        if not path.exists():
            self.skipTest('Preserved DRD plugin not installed')
        indexes = {}
        quest_script = None
        for sig, fid, _, subs in records(path):
            if sig == 'QUST' and fid & 0xFFFFFF == 0xED3:
                quest_script = next(struct.unpack('<I', data)[0] for tag, data in subs if tag == 'SCRI')
            if sig == 'SCPT' and fid & 0xFFFFFF == 0xED4:
                index = None
                for tag, data in subs:
                    if tag == 'SLSD': index = struct.unpack_from('<I', data)[0]
                    if tag == 'SCVR': indexes[text(data)] = index
        self.assertEqual(quest_script & 0xFFFFFF, 0xED4)
        for n in range(1, 5):
            self.assertEqual(indexes[f'aIngEffect{n}Known'], 0x26 + n)

    def test_loaded_profile_works_in_both_masks(self):
        p, _ = discovery_from_save(self.save, self.arrays, self.catalog)
        full = project(self.catalog, p, scheme='full')
        hidden = project(self.catalog, p, scheme='hide_unknown')
        opaque = project(self.catalog, p, scheme='opaque_unknown', key=b'synthetic test key')
        self.assertEqual(len(full.ingredients[0].effects), 2)
        self.assertEqual(len(hidden.ingredients[0].effects), 1)
        self.assertIsNone(opaque.ingredients[0].effects[1].effect_id)
        # Known/unknown and unknown/unknown preserve equality without name propagation.
        target = CatalogEffect(2, 'B', 'Secret')
        catalog = Catalog('matching', tuple(CatalogIngredient(f'{n:08X}', '', str(n),
                          (CatalogEffect(1, 'A', 'Known'), target), 'Oblivion.esm') for n in range(1, 4)))
        p = catalog.profile([('00000001', 1), ('00000002', 1), ('00000003', 1), ('00000002', 2)])
        for second in ('00000002', '00000003'):
            for scheme, expected in (('full', (2, 0)), ('hide_unknown', (1, 0)), ('opaque_unknown', (1, 1))):
                view = project(catalog, p, scheme=scheme, key=b'synthetic test key')
                result = match_projection(view, ['00000001', second])
                self.assertEqual((len(result['known_effects']), result['unknown_effect_count']), expected)
                if scheme == 'opaque_unknown': self.assertNotIn('Secret', str(result))


if __name__ == '__main__':
    unittest.main()
