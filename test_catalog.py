import sqlite3
import unittest
from pathlib import Path

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(Path(__file__).resolve().parent/'alchemy.sqlite')
    def tearDown(self):
        self.db.close()
    def test_integrity(self):
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_totals(self):
        for table,count in [('ingredients',173),('ingredient_effects',656)]:
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],count)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ingredients WHERE provenance='drd_script'").fetchone()[0],18)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM effect_counts WHERE ingredient_count>0').fetchone()[0],67)
    def test_mod_lists(self):
        expected={'MS39Nirnroot':['Damage Health','Night-Eye','Fortify Health','Fortify Fatigue'],
          'MandrakeRoot':['Resist Poison','Cure Disease','Cure Poison','Fortify Willpower'],
          'CinnabarPolyporeCap01':['Restore Endurance','Fortify Endurance','Fortify Personality','Reflect Spell']}
        for edid,names in expected.items():
            rows=self.db.execute('SELECT effect FROM ingredient_effect_list WHERE editor_id=? ORDER BY slot',(edid,)).fetchall()
            self.assertEqual([r[0] for r in rows],names)
    def test_inheritance(self):
        # Every unmodified list must exactly equal its stored baseline, including order.
        rows=self.db.execute('''SELECT ie.ingredient_id,ie.slot,ie.effect_id FROM ingredient_effects ie
          JOIN ingredients i ON i.form_id=ie.ingredient_id WHERE i.provenance='vanilla'
          EXCEPT SELECT * FROM vanilla_effects''').fetchall()
        self.assertEqual(rows,[])
    def test_count_distinct_not_slots(self):
        self.assertEqual(self.db.execute("SELECT ingredient_count FROM effect_counts WHERE effect_id='DGHE'").fetchone()[0],46)
    def test_deadly_poison_is_canonical(self):
        identity = 'SEFF:000C4319:Deadly Poison'
        self.assertEqual(self.db.execute("SELECT effect_id, name FROM effects WHERE script_form_id='000C4319'").fetchall(),
                         [(identity, 'Deadly Poison')])
        self.assertEqual(self.db.execute("SELECT effect_id FROM vanilla_effects WHERE ingredient_id='000918F0'").fetchall(), [(identity,)])
        self.assertEqual(self.db.execute("SELECT effect_id FROM ingredient_effects WHERE ingredient_id='000918F0'").fetchall(), [(identity,)])
    def test_special_script_effects_separate(self):
        self.assertGreater(self.db.execute("SELECT COUNT(*) FROM effects WHERE code='SEFF'").fetchone()[0],1)

if __name__=='__main__':
    unittest.main()
