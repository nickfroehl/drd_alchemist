"""Live source extraction check; not needed to use the shipped formula data."""
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from alchemy_core.paths import PROJECT_ROOT
from scripts.extract_brewing import extract


@unittest.skipUnless((PROJECT_ROOT / 'sources/Oblivion.esm').is_file(), 'local Oblivion.esm required')
class ExtractBrewingTests(unittest.TestCase):
    def test_raw_records_all_tiers(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'brewing.json'
            data = extract(output=output)
            self.assertEqual(data, json.loads(output.read_text(encoding='utf8')))
        rows={a['editor_id']:a for a in data['apparatus']}
        self.assertEqual(len(rows),23)
        for stem,typ,weight in [('MortarPestle',0,1),('Alembic',1,7),('Calcinator',2,5),('Retort',3,3)]:
            for suffix,q,wdelta in [('',10,0),('Apprentice',25,.25),('Journeyman',50,.5),('Expert',75,.75),('Master',100,1)]:
                edid=stem+suffix
                if edid=='AlembicJourneyman': edid='AlembicJourneyMan'
                a=rows[edid]
                self.assertEqual(a['type'],typ)
                self.assertEqual(a['quality'],q)
                self.assertEqual(a['weight'],weight+wdelta)
                self.assertNotEqual(a['quality'],a['weight'])
                raw=bytes.fromhex(a['data_hex'])
                self.assertEqual(len(raw),13)
                self.assertEqual(struct.unpack_from('<f',raw,9)[0],q)
                self.assertEqual(struct.unpack_from('<f',raw,5)[0],weight+wdelta)
        for edid,q,weight in [('CGMortarPestle',10,1),('SE38Item8',25,1.25),('SE38MuseumItem8',25,1.25)]:
            self.assertEqual(rows[edid]['quality'],q)
            self.assertEqual(rows[edid]['weight'],weight)
        self.assertEqual(rows['MortarPestle']['data_hex'],'00190000000000803f00002041')
        self.assertEqual(rows['MortarPestle']['value'],25)
        self.assertEqual(rows['MortarPestleMaster']['value'],1000)
