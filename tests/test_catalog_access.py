from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from alchemy_core.catalog_access import CatalogAccess, Lens, UnsupportedViewOperation
from alchemy_core.discovery import Catalog, CatalogIngredient, CatalogEffect
from alchemy_core.brew import Player, brew
from alchemy_core.paths import PROJECT_ROOT

X,Y,Z='00000001','00000002','00000003'
KEY=b'catalog-view-test-key-only'

class ViewTests(unittest.TestCase):
    def setUp(self):
        self.access=CatalogAccess(Catalog('fixture',tuple(CatalogIngredient(fid,name,name,(
            CatalogEffect(1,'A','Effect A','CODE',False),
            CatalogEffect(2,'B','Secret B','SECR',True)))
            for fid,name in [(X,'X'),(Y,'Y'),(Z,'Z')])))
        self.profile=self.access.profile([(X,1),(Y,1),(Y,2)])
    def test_same_access_contract_all_lenses(self):
        for lens in [Lens(),Lens('hide_unknown',self.profile),Lens('opaque_unknown',self.profile,KEY)]:
            view=self.access.view(lens)
            with patch('sqlite3.connect',side_effect=AssertionError('raw DB accessed')):
                self.assertEqual(view.inspect(X).ingredient_id,X)
                self.assertTrue(view.ingredients())
                self.assertTrue(view.effects())
                self.assertTrue(view.memberships(X))
                self.assertTrue(view.find_ingredients('X'))
                self.assertEqual(len(view.ingredients_with_effect('A')),view.count_ingredients('A'))
                self.assertTrue(view.match([X,Y])['has_shared_effects'])
                result=brew(['X','Y'],view=view,database='must-not-open.sqlite')
                self.assertTrue(result)
    def test_hide_lens_applies_to_every_catalog_operation(self):
        view=self.access.view(Lens('hide_unknown',self.profile))
        self.assertEqual(len(view.ingredients()),2)
        self.assertEqual(view.count_ingredients('B'),1)
        self.assertEqual([i.ingredient_id for i in view.ingredients_with_effect('B')],[Y])
        self.assertEqual(len(view.inspect(X).effects),1)
        self.assertEqual(view.find_ingredients('Z'),())
        with self.assertRaises(ValueError): view.resolve(Z)
        self.assertEqual(sum(e.ingredient_count for e in view.effects()),3)
    def test_opaque_identity_is_not_global_disclosure(self):
        view=self.access.view(Lens('opaque_unknown',self.profile,KEY))
        self.assertEqual(view.count_ingredients('B'),1)
        self.assertEqual([m.ingredient_id for m in view.find_effect_memberships('Secret B')],[Y])
        token=view.inspect(X).effects[1].match_id
        self.assertEqual(view.count_ingredients(token),3)
        self.assertEqual(len(view.find_effect_memberships(token)),3)
        e=view.inspect(X).effects[1]
        self.assertIsNone(e.name)
        self.assertIsNone(e.code)
        self.assertIsNone(e.hostile)
        r=brew(['X','Y'],view=view)
        self.assertEqual(r['unknown_effect_count'],1)
        self.assertNotIn('Secret B',json.dumps(r))
        self.assertNotIn('SECR',json.dumps(r))
    def test_subsets_do_not_restore_hidden_data(self):
        v=self.access.view(Lens('opaque_unknown',self.profile,KEY)).subset(lambda i:i.ingredient_id in (X,Z))
        self.assertEqual(v.count_ingredients('B'),0)
        self.assertFalse(any(m.name=='Secret B' for m in v.memberships()))
    def test_advanced_masked_operations_fail_closed(self):
        for lens in [Lens('hide_unknown',self.profile),Lens('opaque_unknown',self.profile,KEY)]:
            with patch('sqlite3.connect',side_effect=AssertionError('raw DB accessed')):
                with self.assertRaises(UnsupportedViewOperation):
                    brew(['X','Y'],view=self.access.view(lens),player=Player(),database='missing')
    def test_empty_full_catalog_members_retained(self):
        a=CatalogAccess(Catalog('empty',(CatalogIngredient(X,'X','X',()),)))
        self.assertEqual(len(a.view().ingredients()),1)
        self.assertEqual(a.view().effects(),())
    def test_invalid_configuration_and_isolation(self):
        with self.assertRaises(ValueError):self.access.view(Lens('opaque_unknown'))
        with self.assertRaises(ValueError):self.access.view(Lens('full',self.profile))
        before=asdict(self.access.view().projection)
        self.access.view(Lens('hide_unknown',self.profile))
        self.assertEqual(asdict(self.access.view().projection),before)
    def test_real_full_view_matches_database_baseline(self):
        view=CatalogAccess.from_sqlite().view()
        self.assertEqual(len(view.ingredients()),173)
        self.assertEqual(len(view.effects()),67)
        self.assertEqual(len(view.memberships()),656)
        self.assertEqual(view.count_ingredients('DGHE'),46)
        with patch('sqlite3.connect',side_effect=AssertionError('raw DB accessed')):
            r=brew(['Apple','Flour'],player=Player(),view=view)
            self.assertEqual(r['base_gold_value'],13)
    def test_cli_uses_selected_lens_across_operations(self):
        access=CatalogAccess.from_sqlite()
        profile=access.profile([('0003365D',1),('00033674',1)])
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'profile.json';path.write_text(profile.dumps(),encoding='utf8')
            key=Path(directory)/'key';key.write_bytes(KEY)
            options=['--lens','hide_unknown','--discovery-profile',str(path)]
            def run(script,*args):
                return subprocess.run([sys.executable, '-B', str(PROJECT_ROOT/script), *args],
                                      cwd=directory, capture_output=True, text=True)
            r=run('brew.py','Apple','Flour','--advanced')
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout)['base_gold_value'],13)
            for command,args in [('ingredients',[]),('effects',[]),('ingredient',['Apple']),('effect',['Restore Fatigue'])]:
                r=run('alchemy.py',command,*args,*options)
                self.assertEqual(r.returncode,0,r.stderr)
                self.assertNotIn('Damage Health',r.stdout)
                self.assertNotIn('Mandrake',r.stdout)
            r=run('brew.py','Apple','Flour',*options)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout)['known_effects'][0]['effect_id'],'REFA')
            r=run('brew.py','Apple','Flour','--advanced',*options)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('requires the full lens',r.stderr)
            r=run('alchemy.py','ingredient','Apple','--lens','opaque_unknown','--discovery-profile',str(path),'--opaque-key',str(key))
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('Unknown Effect',r.stdout)
            self.assertNotIn('Damage Health',r.stdout)

if __name__=='__main__':unittest.main()
